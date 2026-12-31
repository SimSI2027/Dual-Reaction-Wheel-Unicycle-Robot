<#
.SYNOPSIS
    Starts Balance Control; builds it first if it is missing or older than its source.
.PARAMETER Demo
    Simulated robots only: nothing is sent over Bluetooth.
.PARAMETER Camera
    The app hears the camera tool (camera/) and may tell the robot its true place while it stands. Off without it.
.EXAMPLE
    .\Start-BalanceControl.ps1 -Demo
#>
[CmdletBinding()]
param([switch]$Demo, [switch]$Camera)

$ErrorActionPreference = 'Stop'
$app = Join-Path $PSScriptRoot 'app'
$exe = Join-Path $PSScriptRoot '.local\publish\BalanceControl.exe'

$sources = @(Get-ChildItem (Join-Path $app 'src') -Recurse -File |
        Where-Object { $_.FullName -notmatch '[\\/](bin|obj)[\\/]' })
$sources += Get-ChildItem $app -File | Where-Object { $_.Extension -in '.props', '.json' }
$newest = ($sources | Measure-Object LastWriteTime -Maximum).Maximum

if (-not (Test-Path $exe)) {
    Write-Host 'Balance Control is not built yet. Building...'
    & (Join-Path $PSScriptRoot 'scripts\build.ps1')
}
elseif ((Get-Item $exe).LastWriteTime -lt $newest) {
    Write-Host 'The source is newer than the app. Building...'
    & (Join-Path $PSScriptRoot 'scripts\build.ps1')
}

$options = @()
if ($Demo) { $options += '--demo' }
if ($Camera) { $options += '--camera' }
if ($options) { Start-Process $exe -ArgumentList $options }
else { Start-Process $exe }
