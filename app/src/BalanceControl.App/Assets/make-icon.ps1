# Draws the Balance Control app icon (a reaction wheel balancing on its mast) with WPF and writes
# the PNG sizes and a multi-size .ico next to this script. Run from any folder:
#   pwsh -File app/src/BalanceControl.App/Assets/make-icon.ps1
Add-Type -AssemblyName PresentationCore, PresentationFramework, WindowsBase
$assets = $PSScriptRoot
New-Item -ItemType Directory -Force $assets | Out-Null

function New-Brush([string]$hex) { $b = [Windows.Media.SolidColorBrush]::new([Windows.Media.ColorConverter]::ConvertFromString($hex)); $b.Freeze(); $b }
function New-Pen($brush, [double]$width) {
    $p = [Windows.Media.Pen]::new($brush, $width)
    $p.StartLineCap = 'Round'; $p.EndLineCap = 'Round'; $p.Freeze(); $p
}

function Render([int]$size) {
    $visual = [Windows.Media.DrawingVisual]::new()
    $dc = $visual.RenderOpen()
    $dc.PushTransform([Windows.Media.ScaleTransform]::new($size / 256.0, $size / 256.0))
    $bg = [Windows.Media.LinearGradientBrush]::new(
        [Windows.Media.ColorConverter]::ConvertFromString('#2B8BEB'),
        [Windows.Media.ColorConverter]::ConvertFromString('#0B4E9E'), 45.0)
    $bg.Freeze()
    $inset = if ($size -le 24) { 4 } else { 16 }
    $radius = if ($size -le 24) { 40 } else { 56 }
    $dc.DrawRoundedRectangle($bg, $null, [Windows.Rect]::new($inset, $inset, 256 - 2 * $inset, 256 - 2 * $inset), $radius, $radius)
    $white = New-Brush '#FFFFFF'
    $stroke = if ($size -le 24) { 22 } else { 14 }
    $pen = New-Pen $white $stroke
    # Reaction wheel, hub, mast and ground.
    $dc.DrawEllipse($null, $pen, [Windows.Point]::new(128, 108), 52, 52)
    $dc.DrawEllipse($white, $null, [Windows.Point]::new(128, 108), 12, 12)
    $dc.DrawLine($pen, [Windows.Point]::new(128, 160), [Windows.Point]::new(128, 196))
    $dc.DrawLine($pen, [Windows.Point]::new(72, 200), [Windows.Point]::new(184, 200))
    if ($size -ge 32) {
        # Rotation arc.
        $arc = [Windows.Media.StreamGeometry]::new()
        $ctx = $arc.Open()
        $ctx.BeginFigure([Windows.Point]::new(128 + 74 * [Math]::Sin(-0.35), 108 - 74 * [Math]::Cos(-0.35)), $false, $false)
        $ctx.ArcTo([Windows.Point]::new(128 + 74 * [Math]::Sin(1.25), 108 - 74 * [Math]::Cos(1.25)), [Windows.Size]::new(74, 74), 0, $false, 'Clockwise', $true, $false)
        $ctx.Close(); $arc.Freeze()
        $dc.DrawGeometry($null, (New-Pen (New-Brush '#9CD3FF') 10), $arc)
    }
    $dc.Pop()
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
