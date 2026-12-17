<#
.SYNOPSIS
    Starts Claude Code in bench mode: app and bench work that needs the owner's private folder.
.DESCRIPTION
    Plain `claude` is the clean-room mode: .claude/settings.json keeps the private folder and all vendor material out of reach.
    Those rules cannot be lifted by other rules, so bench mode leaves that file out (--setting-sources user,local). This also
    leaves out .claude/CLAUDE.md, which therefore goes in as part of the system prompt: the safety rules hold in both modes.
    A bench session may not change the open firmware (firmware/): it has seen what the firmware must not be written from.
.EXAMPLE
    .\bench.ps1
.EXAMPLE
    .\bench.ps1 --continue
#>
$ErrorActionPreference = 'Stop'
$rules = Join-Path $PSScriptRoot '.claude/CLAUDE.md'
if (-not (Test-Path $rules)) { throw 'The safety rules (.claude/CLAUDE.md) are missing. Not started.' }
$private = if ($env:DRW_PRIVATE) { $env:DRW_PRIVATE } else { Join-Path $PSScriptRoot '../../Private/DRW-Unicycle' }
if (-not (Test-Path $private -PathType Container)) { throw 'The private folder was not found. Set DRW_PRIVATE to it.' }
$private = (Resolve-Path $private).Path
$mode = 'BENCH MODE: app and bench work. The private folder may be read; nothing from it may be published. ' +
    'Never change anything under firmware/, by any tool: that is clean-room work (docs/firmware-spec/CLEANROOM.md).'

Push-Location $PSScriptRoot
try {
    & claude --add-dir $private --disallowedTools 'Edit(/firmware/**)' --setting-sources 'user,local' `
        --append-system-prompt-file $rules --append-system-prompt $mode @args
    exit $LASTEXITCODE
}
finally { Pop-Location }
