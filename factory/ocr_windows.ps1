param([string]$Path, [switch]$Structured, [string]$Language = 'en-US', [string]$BatchManifest)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null = [Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]
$null = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Await($op, [Type]$t) { $task = $asTask.MakeGenericMethod($t).Invoke($null, @($op)); $task.Wait(-1) | Out-Null; $task.Result }
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new($Language))
if ($null -eq $engine) { throw "Windows OCR language unavailable: $Language" }
function Read-OcrImage([string]$ImagePath, [bool]$Geometry) {
  $stream = $null
  $bitmap = $null
  try {
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImagePath)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    if (-not $Geometry) { $result.Lines | ForEach-Object { $_.Text }; return }
    $lines = @($result.Lines | ForEach-Object {
        $words = @($_.Words | ForEach-Object {
            $b = $_.BoundingRect
            @{text=$_.Text; bbox=@($b.X,$b.Y,$b.Width,$b.Height)}
        })
        @{text=$_.Text; words=$words}
    })
    @{schema='windows.ocr-geometry/v1'; engine="Windows.Media.Ocr/$Language";
      engine_version=[Environment]::OSVersion.VersionString; angle=$result.TextAngle;
      width=$bitmap.PixelWidth; height=$bitmap.PixelHeight; confidence=$null; lines=$lines}
  } finally {
    if ($null -ne $bitmap) { $bitmap.Dispose() }
    if ($null -ne $stream) { $stream.Dispose() }
  }
}
if ($BatchManifest) {
    if ($Path) { throw 'Use Path or BatchManifest, not both' }
    $request = Get-Content -LiteralPath $BatchManifest -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($request.schema -ne 'windows.ocr-batch-request/v1') { throw 'Invalid OCR batch schema' }
    $rows = @($request.paths | ForEach-Object {
        $imagePath = [string]$_
        try { @{path=$imagePath; evidence=(Read-OcrImage $imagePath $true); error=$null} }
        catch { @{path=$imagePath; evidence=$null; error=$_.Exception.Message} }
    })
    @{schema='windows.ocr-batch/v1'; results=$rows} | ConvertTo-Json -Depth 12 -Compress
} elseif ($Structured) {
    Read-OcrImage $Path $true | ConvertTo-Json -Depth 8 -Compress
} else { Read-OcrImage $Path $false }
