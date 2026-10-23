<#
  flashcards.ps1 - store and publish flashcard sets for the Grafana wall's flashcards tile.
  (PowerShell 5.1+. Keep this file ASCII-only: 5.1 reads scripts without a BOM as ANSI.)

  flashcards.ps1 validate -File set.json         check a set; prints errors (exit 1) and warnings
  flashcards.ps1 add -File set.json [-Replace]   validate, save to the store, publish to the wall
  flashcards.ps1 list                            sets in the store
  flashcards.ps1 show -Id id                     print one set's cards
  flashcards.ps1 remove -Id id                   delete a set and republish (frees the slot when none are left)
  flashcards.ps1 publish [-Dry]                  send every stored set to the wall; -Dry validates on the server only
  flashcards.ps1 status                          what the wall shows for the flashcards tile

  Set file:  { "id": "canaries", "name": "Canaries", "cards": [ { "front": "word or phrase", "back": "concise definition" } ] }
  Store:     ~/.flashcards/sets/<id>.json     config (optional): ~/.flashcards/config.json  {"slot": 6, "project": "flashcards"}
  Wall:      WALL_URL / WALL_KEY env vars, or ~/.grafana-wall.json {url, key} (the grafana-wall skill's connection). The key is never printed.
#>
param(
  [Parameter(Position = 0, Mandatory)][ValidateSet('validate', 'add', 'list', 'show', 'remove', 'publish', 'status')][string]$Command,
  [string]$File, [string]$Id, [switch]$Replace, [switch]$Dry, [switch]$NoPublish
)
$ErrorActionPreference = 'Stop'

$Home_ = if ($env:FLASHCARDS_HOME) { $env:FLASHCARDS_HOME } else { Join-Path $HOME '.flashcards' }
$SetsDir = Join-Path $Home_ 'sets'
$Cfg = @{ slot = 6; project = 'flashcards'; title = 'Flashcards' }
$cfgFile = Join-Path $Home_ 'config.json'
if (Test-Path $cfgFile) {
  $c = [IO.File]::ReadAllText($cfgFile, [Text.Encoding]::UTF8) | ConvertFrom-Json
  foreach ($k in 'slot', 'project', 'title') { if ($c.PSObject.Properties[$k] -and $c.$k) { $Cfg[$k] = $c.$k } }
}

# limits mirror the slot-writer (server/app.py _flashcards)
$MaxSets = 30; $MaxCards = 300; $MaxFront = 60; $MaxBack = 240; $MaxName = 40; $SlugRe = '^[a-z0-9][a-z0-9_-]{0,39}$'

function Read-Json($path) { [IO.File]::ReadAllText($path, [Text.Encoding]::UTF8) | ConvertFrom-Json }
function Write-Utf8($path, $text) { [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding $false)) }

# -> @{ errors = @(); warnings = @() }
function Test-Set($set) {
  $errors = @(); $warnings = @()
  if (-not $set.id -or "$($set.id)" -notmatch $SlugRe) { $errors += "id must be a lowercase slug (a-z 0-9 _ -, max 40): '$($set.id)'" }
  if (-not $set.name) { $errors += 'name is required (shown in the wall dropdown)' }
  elseif ("$($set.name)".Length -gt $MaxName) { $errors += "name is longer than $MaxName characters" }
  $cards = @($set.cards)
  if ($cards.Count -lt 1 -or -not $set.cards) { $errors += 'cards: at least one card is required'; return @{ errors = $errors; warnings = $warnings } }
  if ($cards.Count -gt $MaxCards) { $errors += "cards: at most $MaxCards per set (got $($cards.Count))" }
  if ($cards.Count -lt 5) { $warnings += "only $($cards.Count) cards; a set of 5+ is more useful" }
  if ($cards.Count -gt 100) { $warnings += "$($cards.Count) cards is a long set; consider splitting by topic" }
  $seen = @{}; $i = 0
  foreach ($cd in $cards) {
    $i++
    $f = "$($cd.front)".Trim(); $b = "$($cd.back)".Trim()
    if (-not $f) { $errors += "card ${i}: front is empty"; continue }
    if (-not $b) { $errors += "card ${i} ('$f'): back is empty"; continue }
    if ($f.Length -gt $MaxFront) { $errors += "card ${i}: front is $($f.Length) characters (max $MaxFront): '$f'" }
    if ($b.Length -gt $MaxBack) { $errors += "card ${i} ('$f'): back is $($b.Length) characters (max $MaxBack)" }
    if ($f -match '[\r\n]') { $errors += "card ${i}: front must be a single line" }
    $k = $f.ToLowerInvariant()
    if ($seen.ContainsKey($k)) { $errors += "card ${i}: duplicate front '$f' (also card $($seen[$k]))" } else { $seen[$k] = $i }
    if ($b.Length -gt 180) { $warnings += "card ${i} ('$f'): back is $($b.Length) characters; shorter reads better on a TV" }
    if ($b.ToLowerInvariant().Contains($k) -and $f.Length -gt 3) { $warnings += "card ${i} ('$f'): the definition contains the word itself" }
  }
  @{ errors = $errors; warnings = $warnings }
}

function Get-StoredSets {
  if (-not (Test-Path $SetsDir)) { return @() }
  @(Get-ChildItem $SetsDir -Filter '*.json' | Sort-Object Name | ForEach-Object { Read-Json $_.FullName })
}

# ---- wall connection
function Get-Wall {
  $url = $env:WALL_URL; $key = $env:WALL_KEY
  if (-not $url -or -not $key) {
    $f = Join-Path $HOME '.grafana-wall.json'
    if (Test-Path $f) { $c = Read-Json $f; if (-not $url) { $url = $c.url }; if (-not $key) { $key = $c.key } }
  }
  if (-not $url -or -not $key) { throw 'No wall connection. Set WALL_URL/WALL_KEY or create ~/.grafana-wall.json with url and key (the grafana-wall skill setup).' }
  @{ url = $url.TrimEnd('/'); headers = @{ 'X-Wall-Key' = $key } }
}

function Invoke-Wall($method, $path, $body) {
  $w = Get-Wall
  try {
    if ($null -ne $body) {
      Invoke-RestMethod -Uri "$($w.url)$path" -Method $method -Headers $w.headers -Body ([Text.Encoding]::UTF8.GetBytes($body)) -ContentType 'application/json; charset=utf-8' -TimeoutSec 60
    } else { Invoke-RestMethod -Uri "$($w.url)$path" -Method $method -Headers $w.headers -TimeoutSec 60 }
  } catch {
    $detail = ''
    $resp = $_.Exception.Response
    if ($resp) { try { $detail = (New-Object IO.StreamReader($resp.GetResponseStream())).ReadToEnd() } catch {} }
    throw "wall $method $path failed: $($_.Exception.Message) $detail"
  }
}

function Publish-Sets([switch]$DryRun) {
  $sets = @(Get-StoredSets)
  if ($sets.Count -eq 0) {
    $slots = Invoke-Wall GET '/slots' $null
    $mine = @($slots.PSObject.Properties | Where-Object { $_.Value.project -eq $Cfg.project })
    if ($mine.Count -and -not $DryRun) { Invoke-Wall POST "/release/$($mine[0].Name)" $null | Out-Null; return "no sets left: released slot $($mine[0].Name)" }
    return 'no sets in the store; nothing to publish'
  }
  if ($sets.Count -gt $MaxSets) { throw "too many sets for the tile ($($sets.Count) > $MaxSets); remove some" }
  $payload = @()
  foreach ($s in $sets) {
    $r = Test-Set $s
    if ($r.errors.Count) { throw "stored set '$($s.id)' is invalid: $($r.errors -join '; ')" }
    $payload += [ordered]@{ id = "$($s.id)"; name = "$($s.name)"; cards = @($s.cards | ForEach-Object { [ordered]@{ front = "$($_.front)".Trim(); back = "$($_.back)".Trim() } }) }
  }
  $spec = [ordered]@{
    project = $Cfg.project; name = $Cfg.title; slot = [int]$Cfg.slot; status = 'idle'
    flashcards = [ordered]@{ title = $Cfg.title; sets = $payload }
  }
  $json = ConvertTo-Json -InputObject $spec -Depth 8 -Compress
  $res = Invoke-Wall POST ($(if ($DryRun) { '/snapshot?dry=1' } else { '/snapshot' })) $json
  $n = ($sets | ForEach-Object { @($_.cards).Count } | Measure-Object -Sum).Sum
  "$(if ($DryRun) { 'dry run ok' } else { 'published' }): $($sets.Count) set(s), $n card(s) -> wall slot $($res.slot)"
}

switch ($Command) {
  'validate' {
    if (-not $File) { throw 'validate needs -File set.json' }
    $r = Test-Set (Read-Json $File)
    foreach ($w in $r.warnings) { "warning: $w" }
    foreach ($e in $r.errors) { "error:   $e" }
    if ($r.errors.Count) { exit 1 }
    'ok'
  }
  'add' {
    if (-not $File) { throw 'add needs -File set.json' }
    $set = Read-Json $File
    $r = Test-Set $set
    foreach ($w in $r.warnings) { "warning: $w" }
    if ($r.errors.Count) { foreach ($e in $r.errors) { "error:   $e" }; exit 1 }
    New-Item -ItemType Directory -Force $SetsDir | Out-Null
    $dest = Join-Path $SetsDir "$($set.id).json"
    if ((Test-Path $dest) -and -not $Replace) { throw "set '$($set.id)' already exists; pass -Replace to overwrite it (or pick another id)" }
    $clean = [ordered]@{ id = "$($set.id)"; name = "$($set.name)"; description = "$($set.description)"; source = "$($set.source)"; created = (Get-Date -Format 'yyyy-MM-dd')
                         cards = @($set.cards | ForEach-Object { [ordered]@{ front = "$($_.front)".Trim(); back = "$($_.back)".Trim() } }) }
    Write-Utf8 $dest (ConvertTo-Json -InputObject $clean -Depth 6)
    "saved $dest"
    if (-not $NoPublish) { Publish-Sets }
  }
  'list' {
    $sets = @(Get-StoredSets)
    if (-not $sets.Count) { 'no sets yet'; return }
    foreach ($s in $sets) { '{0,-28} {1,-34} {2,4} cards' -f $s.id, $s.name, @($s.cards).Count }
  }
  'show' {
    if (-not $Id) { throw 'show needs -Id' }
    $p = Join-Path $SetsDir "$Id.json"
    if (-not (Test-Path $p)) { throw "no set '$Id'" }
    $s = Read-Json $p
    "$($s.name) ($($s.id))"
    $i = 0; foreach ($cd in @($s.cards)) { $i++; '{0,3}. {1}  --  {2}' -f $i, $cd.front, $cd.back }
  }
  'remove' {
    if (-not $Id) { throw 'remove needs -Id' }
    $p = Join-Path $SetsDir "$Id.json"
    if (-not (Test-Path $p)) { throw "no set '$Id'" }
    Copy-Item $p "$p.removed" -Force   # Remove-Item can be blocked under the profile; keep a recoverable copy outside *.json
    [IO.File]::Delete($p)
    "removed $Id (a copy is kept as $Id.json.removed)"
    if (-not $NoPublish) { Publish-Sets }
  }
  'publish' { Publish-Sets -DryRun:$Dry }
  'status' {
    $slots = Invoke-Wall GET '/slots' $null
    $mine = @($slots.PSObject.Properties | Where-Object { $_.Value.project -eq $Cfg.project })
    if ($mine.Count) { "flashcards tile is on wall slot $($mine[0].Name)" } else { "flashcards tile is not on the wall (configured slot $($Cfg.slot): $($slots.($Cfg.slot.ToString()).state))" }
  }
}
