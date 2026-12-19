# Draws the Balance Control app icon (the mark: the robot's own outline, docs/design/BRAND.md) with WPF and writes
# the PNG sizes and a multi-size .ico next to this script. Run from any folder:
#   pwsh -File app/src/BalanceControl.App/Assets/make-icon.ps1
Add-Type -AssemblyName PresentationCore, PresentationFramework, WindowsBase
$assets = $PSScriptRoot
New-Item -ItemType Directory -Force $assets | Out-Null

# The mark itself: one place for it, docs/design/mark/make-mark.ps1.
. (Join-Path $PSScriptRoot '../../../../docs/design/mark/make-mark.ps1') -DefinitionsOnly

function Render([int]$size) {
    $visual = [Windows.Media.DrawingVisual]::new()
    $dc = $visual.RenderOpen()
    Draw-Mark $dc $size $true
    $dc.Close()
    $bmp = [Windows.Media.Imaging.RenderTargetBitmap]::new($size, $size, 96, 96, [Windows.Media.PixelFormats]::Pbgra32)
    $bmp.Render($visual)
    $encoder = [Windows.Media.Imaging.PngBitmapEncoder]::new()
    $encoder.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bmp))
    $stream = [IO.MemoryStream]::new()
    $encoder.Save($stream)
    , $stream.ToArray()
}

$icoSizes = 16, 20, 24, 32, 40, 48, 64, 256
$images = @{}
foreach ($s in $icoSizes) { $images[$s] = Render $s }
foreach ($s in 16, 32, 64, 256) { [IO.File]::WriteAllBytes((Join-Path $assets "AppIcon-$s.png"), $images[$s]) }

# .ico with PNG-compressed entries.
$ico = [IO.MemoryStream]::new()
$w = [IO.BinaryWriter]::new($ico)
$w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$icoSizes.Count)
$offset = 6 + 16 * $icoSizes.Count
foreach ($s in $icoSizes) {
    $dim = if ($s -ge 256) { 0 } else { $s }
    $w.Write([byte]$dim); $w.Write([byte]$dim); $w.Write([byte]0); $w.Write([byte]0)
    $w.Write([uint16]1); $w.Write([uint16]32); $w.Write([uint32]$images[$s].Length); $w.Write([uint32]$offset)
    $offset += $images[$s].Length
}
foreach ($s in $icoSizes) { $w.Write($images[$s]) }
$w.Flush()
[IO.File]::WriteAllBytes((Join-Path $assets 'BalanceControl.ico'), $ico.ToArray())
Get-ChildItem $assets | Select-Object Name, Length
