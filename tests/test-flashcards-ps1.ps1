<#
  Tests for skills/flashcards/scripts/flashcards.ps1 (validation, store, dry-run publish).
  Run: powershell -NoProfile -ExecutionPolicy Bypass -File tests\test-flashcards-ps1.ps1
  Uses a throwaway FLASHCARDS_HOME; the live-wall check is a server-side dry run (nothing is drawn) and is skipped when the wall is unreachable.
#>
$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot '..\skills\flashcards\scripts\flashcards.ps1'
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('fc-ps-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $tmp | Out-Null
$env:FLASHCARDS_HOME = Join-Path $tmp 'home'
$fail = 0
function Check($name, $cond, $extra = '') { if ($cond) { "PASS $name" } else { $script:fail++; "FAIL $name  $extra" } }
function Run($cmdArgs) {   # -> @{ out; code }
  $ErrorActionPreference = 'Continue'   # 5.1 turns a child's stderr into a terminating error under 'Stop'
  $o = & powershell -NoProfile -ExecutionPolicy Bypass -File $script @cmdArgs 2>&1 | Out-String
  @{ out = $o; code = $LASTEXITCODE }
}
function Put($name, $obj) { $p = Join-Path $tmp $name; [IO.File]::WriteAllText($p, (ConvertTo-Json -InputObject $obj -Depth 6), (New-Object Text.UTF8Encoding $false)); $p }
function Cards($n) { @(1..$n | ForEach-Object { [ordered]@{ front = "Term $_"; back = "Meaning of term number $_ in this project." } }) }

$good = Put 'good.json' ([ordered]@{ id = 'demo-set'; name = 'Demo set'; cards = (Cards 6) })
$r = Run @('validate', '-File', $good)
Check 'valid set passes' ($r.code -eq 0 -and $r.out -match 'ok') $r.out

$r = Run @('validate', '-File', (Put 'bad-id.json' ([ordered]@{ id = 'Bad Id'; name = 'x'; cards = (Cards 6) })))
Check 'bad id is rejected' ($r.code -eq 1 -and $r.out -match 'lowercase slug') $r.out

$c = Cards 6; $c[0].back = 'x' * 241
$r = Run @('validate', '-File', (Put 'long.json' ([ordered]@{ id = 'long'; name = 'x'; cards = $c })))
Check 'over-long definition is rejected, not cut' ($r.code -eq 1 -and $r.out -match 'max 240') $r.out

$c = Cards 6; $c[1].front = 'term 1'
$r = Run @('validate', '-File', (Put 'dup.json' ([ordered]@{ id = 'dup'; name = 'x'; cards = $c })))
Check 'duplicate front (case-insensitive) is rejected' ($r.code -eq 1 -and $r.out -match 'duplicate') $r.out

$c = Cards 6; $c[2].back = ''
$r = Run @('validate', '-File', (Put 'empty.json' ([ordered]@{ id = 'empty'; name = 'x'; cards = $c })))
Check 'empty definition is rejected' ($r.code -eq 1 -and $r.out -match 'back is empty') $r.out

$r = Run @('validate', '-File', (Put 'nocards.json' ([ordered]@{ id = 'nocards'; name = 'x'; cards = @() })))
Check 'a set with no cards is rejected' ($r.code -eq 1) $r.out

$c = Cards 6; $c[0].front = 'Streak'; $c[0].back = 'The streak of successes since the last error.'
$r = Run @('validate', '-File', (Put 'warn.json' ([ordered]@{ id = 'warn'; name = 'x'; cards = $c })))
Check 'giving the answer away is a warning, not an error' ($r.code -eq 0 -and $r.out -match 'contains the word itself') $r.out

$r = Run @('validate', '-File', (Put 'few.json' ([ordered]@{ id = 'few'; name = 'x'; cards = (Cards 2) })))
Check 'a tiny set is only a warning' ($r.code -eq 0 -and $r.out -match 'only 2 cards') $r.out

# store (no wall needed: -NoPublish)
$r = Run @('add', '-File', $good, '-NoPublish')
Check 'add saves the set' ($r.code -eq 0 -and (Test-Path (Join-Path $env:FLASHCARDS_HOME 'sets\demo-set.json'))) $r.out
$r = Run @('add', '-File', $good, '-NoPublish')
Check 'add refuses to overwrite without -Replace' ($r.code -ne 0 -and $r.out -match 'already exists') $r.out
$r = Run @('add', '-File', $good, '-NoPublish', '-Replace')
Check 'add -Replace overwrites' ($r.code -eq 0) $r.out
$r = Run @('list')
Check 'list shows the set with its card count' ($r.out -match 'demo-set' -and $r.out -match '6 cards') $r.out

# unicode survives the store
$u = Put 'uni.json' ([ordered]@{ id = 'uni'; name = 'Caf' + [char]0xE9 + ' set'; cards = @(1..6 | ForEach-Object { [ordered]@{ front = "Caf$([char]0xE9) $_"; back = "A $([char]0x2192) definition $_" } }) })
Run @('add', '-File', $u, '-NoPublish') | Out-Null
$r = Run @('show', '-Id', 'uni')
Check 'non-ASCII text round-trips through the store' ($r.out.Contains([string][char]0xE9) -and $r.out.Contains([string][char]0x2192)) $r.out

$r = Run @('remove', '-Id', 'uni', '-NoPublish')
Check 'remove deletes the set' ($r.code -eq 0 -and -not (Test-Path (Join-Path $env:FLASHCARDS_HOME 'sets\uni.json'))) $r.out

# live wall: server-side dry run only
$cfg = Join-Path $HOME '.grafana-wall.json'
if ($env:WALL_URL -or (Test-Path $cfg)) {
  $r = Run @('publish', '-Dry')
  if ($r.out -match 'failed: .*(unable to connect|could not be resolved|timed out)') { 'SKIP live dry run (wall unreachable)' }
  else { Check 'live server accepts the stored sets (dry run)' ($r.code -eq 0 -and $r.out -match 'dry run ok: 1 set') $r.out }
} else { 'SKIP live dry run (no wall connection configured)' }

[IO.Directory]::Delete($tmp, $true)
"`n$fail failed"
exit $(if ($fail) { 1 } else { 0 })
