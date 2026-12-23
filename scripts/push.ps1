<#
.SYNOPSIS
    Pushes one branch or tag to origin, after the privacy scan. Any hit blocks the push.
.DESCRIPTION
    Scans every commit origin does not have yet, switches on the same scan as git's pre-push hook for this clone, then
    pushes. It never forces and never skips the hook.
.EXAMPLE
    .\scripts\push.ps1            # the current branch
.EXAMPLE
    .\scripts\push.ps1 v0.6.2     # a tag
#>
[CmdletBinding()]
param([string]$Ref)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
Push-Location (Split-Path $PSScriptRoot)   # this file is in scripts\
try {
    if (-not $Ref) { $Ref = git symbolic-ref --short HEAD }
    if (-not $Ref -or $Ref.StartsWith('-') -or $Ref.Contains(':')) { throw 'Give the name of one branch or tag.' }
    git config core.hooksPath .githooks
    if ($LASTEXITCODE -ne 0) { throw 'PUSH BLOCKED: the pre-push hook could not be switched on.' }

    & python -I .githooks/privacy_scan.py $Ref --not --remotes=origin
    if ($LASTEXITCODE -ne 0) { throw 'PUSH BLOCKED by the privacy scan. Nothing was sent.' }

    git push origin $Ref
    if ($LASTEXITCODE -ne 0) { throw 'The push failed.' }
}
finally { Pop-Location }
