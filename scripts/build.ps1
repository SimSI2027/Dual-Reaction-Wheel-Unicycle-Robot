<#
.SYNOPSIS
    Builds Balance Control into .local\publish\BalanceControl.exe.
.DESCRIPTION
    Needs the .NET 10 SDK. Nothing is written to the repository root and no shortcuts are made.
.PARAMETER Test
    Also runs the C# tests first, with a time limit; a failure stops the build.
.EXAMPLE
    .\scripts\build.ps1
.EXAMPLE
    .\scripts\build.ps1 -Test
#>
[CmdletBinding()]
param([switch]$Test)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot   # this file is in scripts\
$app = Join-Path $root 'app'
$exe = Join-Path $root '.local\publish\BalanceControl.exe'
$testLimitMinutes = 10

if (-not (Get-Command dotnet -ErrorAction SilentlyContinue)) {
    throw 'The .NET 10 SDK is needed to build: https://dotnet.microsoft.com/download'
}

# Never closed from here: the app may be driving the bike, and closing it must send stop first.
if (Get-Process BalanceControl -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $exe }) {
    throw 'Balance Control is running. Close it, then build again.'
}

$started = Get-Date
Push-Location $app   # global.json in app\ picks the SDK
try {
    if ($Test) {
        $run = Start-Process dotnet -ArgumentList 'test' -NoNewWindow -PassThru
        $null = $run.Handle   # keeps the exit code readable after the process ends
        if (-not $run.WaitForExit($testLimitMinutes * 60000)) {
            & taskkill.exe /PID $run.Id /T /F | Out-Null
            throw "The tests did not finish within $testLimitMinutes minutes."
        }
        if ($run.ExitCode -ne 0) { throw 'The tests failed; nothing was published.' }
    }

    & dotnet publish src/BalanceControl.App -p:PublishProfile=win-x64 --nologo
    if ($LASTEXITCODE -ne 0) { throw 'The build failed.' }
}
finally {
    Pop-Location
}

# An unchanged result keeps its old file time; mark it as current for Start-BalanceControl.ps1.
(Get-Item $exe).LastWriteTime = $started
Write-Host 'Built .local\publish\BalanceControl.exe'
