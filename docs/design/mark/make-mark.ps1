# Draws the mark (docs/design/BRAND.md, "The mark") with WPF, from numbers: the robot's own outline.
# One ring standing on a point, two smaller rings above it leaning together like a roof, the plumb line through the point.
# The app's icon (app/src/BalanceControl.App/Assets/make-icon.ps1) draws with the functions of this file, so there is one mark.
#   pwsh -File docs/design/mark/make-mark.ps1
param([switch]$DefinitionsOnly)
Add-Type -AssemblyName PresentationCore, PresentationFramework, WindowsBase
$out = $PSScriptRoot

function New-Paint([string]$hex) { $b = [Windows.Media.SolidColorBrush]::new([Windows.Media.ColorConverter]::ConvertFromString($hex)); $b.Freeze(); $b }
function New-Line($brush, [double]$width) {
    $p = [Windows.Media.Pen]::new($brush, $width); $p.StartLineCap = 'Round'; $p.EndLineCap = 'Round'; $p.Freeze(); $p
}

$ground = New-Paint '#1D2026'   # graphite
$edge = New-Paint '#454B55'
$ink = New-Paint '#FFFFFF'
$plumb = New-Paint '#7CCBFF'    # the sideways blue

function Draw-Mark($dc, [int]$size, [bool]$tile) {
    $small = $size -le 24
    $dc.PushTransform([Windows.Media.ScaleTransform]::new($size / 256.0, $size / 256.0))
    if ($tile) {
        $inset = if ($small) { 4 } else { 12 }
        $radius = if ($small) { 44 } else { 58 }
        # A hairline round the tile keeps it apart from a dark taskbar.
        $dc.DrawRoundedRectangle($ground, [Windows.Media.Pen]::new($edge, $(if ($small) { 10 } else { 4 })), [Windows.Rect]::new($inset, $inset, 256 - 2 * $inset, 256 - 2 * $inset), $radius, $radius)
    }
    if ($small) {
        # The large ring, the point under it, two dots above. No line.
        $dc.DrawEllipse($null, (New-Line $ink 26), [Windows.Point]::new(128, 150), 50, 50)
        $dc.DrawEllipse($plumb, $null, [Windows.Point]::new(128, 226), 15, 15)
        $dc.DrawEllipse($ink, $null, [Windows.Point]::new(84, 62), 20, 20)
        $dc.DrawEllipse($ink, $null, [Windows.Point]::new(172, 62), 20, 20)
    }
    else {
        # The plumb line first: it runs behind the rings, from above the roof to the point on the floor.
        $dc.DrawLine((New-Line $plumb 6), [Windows.Point]::new(128, 34), [Windows.Point]::new(128, 214))
        # The drive wheel.
        $dc.DrawEllipse($null, (New-Line $ink 15), [Windows.Point]::new(128, 164), 44, 44)
        # The two reaction wheels, seen from the side: each 30 degrees from vertical, tops together.
        foreach ($side in -1, 1) {
            $dc.PushTransform([Windows.Media.RotateTransform]::new(-30 * $side, 128 + 40 * $side, 82))  # WPF turns clockwise for positive angles
            $dc.DrawEllipse($null, (New-Line $ink 12), [Windows.Point]::new(128 + 40 * $side, 82), 12, 32)
            $dc.Pop()
        }
        # The point it stands on.
        $dc.DrawEllipse($plumb, $null, [Windows.Point]::new(128, 219), 10, 10)
    }
    $dc.Pop()
}

if ($DefinitionsOnly) { return }

function Save-Png($visual, [int]$width, [int]$height, [string]$path) {
    $bitmap = [Windows.Media.Imaging.RenderTargetBitmap]::new($width, $height, 96, 96, [Windows.Media.PixelFormats]::Pbgra32)
    $bitmap.Render($visual)
    $encoder = [Windows.Media.Imaging.PngBitmapEncoder]::new()
    $encoder.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bitmap))
    $stream = [IO.File]::Create($path); $encoder.Save($stream); $stream.Close()
}

foreach ($size in 16, 24, 32, 64, 256) {
    $visual = [Windows.Media.DrawingVisual]::new()
    $dc = $visual.RenderOpen(); Draw-Mark $dc $size $true; $dc.Close()
    Save-Png $visual $size $size (Join-Path $out "mark-$size.png")
}

# One sheet with every size on a light and on a dark page, to judge them side by side.
$sheet = [Windows.Media.DrawingVisual]::new()
$dc = $sheet.RenderOpen()
$dc.DrawRectangle((New-Paint '#F3F3F3'), $null, [Windows.Rect]::new(0, 0, 460, 300))
$dc.DrawRectangle((New-Paint '#202020'), $null, [Windows.Rect]::new(460, 0, 460, 300))
foreach ($half in 0, 1) {
    $x = 22 + 460 * $half
    foreach ($size in 256, 64, 32, 24, 16) {
        $dc.PushTransform([Windows.Media.TranslateTransform]::new($x, 22))
        Draw-Mark $dc $size $true
        $dc.Pop()
        $x += $size + 18
    }
}
$dc.Close()
Save-Png $sheet 920 300 (Join-Path $out 'mark-sheet.png')
