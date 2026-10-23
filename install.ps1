<#
  install.ps1 - install the /flashcards skill for Claude Code on this machine.
  Copies skills/flashcards to ~/.claude/skills/flashcards (replacing the installed copy) and creates ~/.flashcards/sets.
  Does NOT touch the wall server: see server/DEPLOY.md for that one-time step.

  powershell -NoProfile -ExecutionPolicy Bypass -File install.ps1
  (PowerShell 5.1+. Keep this file ASCII-only.)
#>
$ErrorActionPreference = 'Stop'
$src = Join-Path $PSScriptRoot 'skills\flashcards'
$dst = Join-Path $HOME '.claude\skills\flashcards'
if (-not (Test-Path (Join-Path $src 'SKILL.md'))) { throw "cannot find $src\SKILL.md" }
New-Item -ItemType Directory -Force $dst | Out-Null
# Copy-Item -Force rather than Remove-Item: deleting under the profile can be blocked. Files removed from the repo are not removed here.
Copy-Item (Join-Path $src '*') $dst -Recurse -Force
New-Item -ItemType Directory -Force (Join-Path $HOME '.flashcards\sets') | Out-Null
"installed /flashcards -> $dst"
"sets are stored in $(Join-Path $HOME '.flashcards\sets')"
