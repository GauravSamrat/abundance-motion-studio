param([Parameter(Mandatory=$true)][string]$SpecFile)
# Render a shaped text block (Bengali + Latin) to transparent PNG using GDI+.
# Input JSON (UTF-8): text, pixel_size, line_height, color, align, weight,
#   out_png, out_json.
Add-Type -AssemblyName System.Drawing

$spec = Get-Content $SpecFile -Raw -Encoding UTF8 | ConvertFrom-Json
$text = [string]$spec.text
$lines = $text -split "`n"
$size = [double]$spec.pixel_size
$lineH = $size * [double]$spec.line_height
$pad = [Math]::Ceiling($size * 0.34)
$style = if ($spec.weight -eq 'regular') { [System.Drawing.FontStyle]::Regular } else { [System.Drawing.FontStyle]::Bold }
$family = if ($spec.font_family) { [string]$spec.font_family } else { 'Nirmala UI' }
$font = New-Object System.Drawing.Font($family, [single]$size, $style, [System.Drawing.GraphicsUnit]::Pixel)
$fmt = [System.Drawing.StringFormat]::GenericTypographic.Clone()
$fmt.FormatFlags = $fmt.FormatFlags -bor [System.Drawing.StringFormatFlags]::NoWrap

$tmpBmp = New-Object System.Drawing.Bitmap(4, 4)
$tmpG = [System.Drawing.Graphics]::FromImage($tmpBmp)
$widths = @()
foreach ($ln in $lines) {
    $sz = $tmpG.MeasureString($ln, $font, [System.Drawing.PointF]::Empty, $fmt)
    $widths += [double]$sz.Width
}
$tmpG.Dispose()
$tmpBmp.Dispose()

$blockW = ($widths | Measure-Object -Maximum).Maximum
if ($null -eq $blockW) { $blockW = 1.0 }
$bw = [int][Math]::Ceiling($blockW + 2 * $pad)
$bh = [int][Math]::Ceiling($lineH * $lines.Count + 2 * $pad)
$bmp = New-Object System.Drawing.Bitmap($bw, $bh)
$g = [System.Drawing.Graphics]::FromImage($bmp)
$g.Clear([System.Drawing.Color]::Transparent)
$g.TextRenderingHint = [System.Drawing.Text.TextRenderingHint]::AntiAlias
$g.SmoothingMode = [System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
$col = [System.Drawing.ColorTranslator]::FromHtml([string]$spec.color)
$brush = New-Object System.Drawing.SolidBrush($col)
$align = [string]$spec.align
for ($i = 0; $i -lt $lines.Count; $i++) {
    $ln = [string]$lines[$i]
    $w = [double]$widths[$i]
    if ($align -eq 'left') { $x = $pad }
    elseif ($align -eq 'right') { $x = $pad + $blockW - $w }
    else { $x = $pad + ($blockW - $w) / 2.0 }
    $y = $pad + $i * $lineH
    $pt = New-Object System.Drawing.PointF([single]$x, [single]$y)
    $g.DrawString($ln, $font, $brush, $pt, $fmt)
}
$g.Dispose()
$bmp.Save([string]$spec.out_png, [System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()
$metrics = @{
    block_w = [double]$blockW
    line_h = [double]$lineH
    pad = [double]$pad
    width = $bw
    height = $bh
    lines = $lines.Count
}
$metrics | ConvertTo-Json | Set-Content -Path ([string]$spec.out_json) -Encoding UTF8
