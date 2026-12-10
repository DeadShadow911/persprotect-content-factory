$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing
$factoryRoot=Split-Path $PSScriptRoot -Parent
$lessonRoot=Join-Path (Split-Path $factoryRoot -Parent) 'AI generation/ai-kreativ-challenge'
$dest=Join-Path $factoryRoot '.test39/examples'
[IO.Directory]::CreateDirectory($dest) | Out-Null
$font=New-Object Drawing.Font('Arial',12)
foreach($pair in @(@(1,'images'),@(3,'files'),@(3,'homework'),@(2,'files'))){
  $files=@(Get-ChildItem -LiteralPath (Join-Path $lessonRoot ("urok-"+$pair[0]+"/"+$pair[1])) -File | Where-Object {$_.Extension -in @('.png','.jpg','.jpeg')} | Sort-Object Name)
  for($start=0;$start -lt $files.Count;$start+=24){
    $sheet=New-Object Drawing.Bitmap(1440,1040)
    $graphics=[Drawing.Graphics]::FromImage($sheet)
    $graphics.Clear([Drawing.Color]::LightGray)
    for($i=0;$i -lt 24 -and ($start+$i) -lt $files.Count;$i++){
      $file=$files[$start+$i]
      $source=[Drawing.Image]::FromFile($file.FullName)
      $scale=[Math]::Min(224.0/$source.Width,234.0/$source.Height)
      $w=[int]($source.Width*$scale);$h=[int]($source.Height*$scale)
      $x=($i%6)*240;$y=[int][Math]::Floor($i/6)*260
      $graphics.DrawImage($source,[int]($x+(240-$w)/2),$y,$w,$h)
      $graphics.DrawString($file.Name,$font,[Drawing.Brushes]::Black,[single]($x+8),[single]($y+239))
      $source.Dispose()
    }
    $target=Join-Path $dest ($pair[0].ToString()+'-'+$pair[1]+'-'+([int]($start/24)+1).ToString()+'.jpg')
    $sheet.Save($target,[Drawing.Imaging.ImageFormat]::Jpeg)
    $graphics.Dispose();$sheet.Dispose()
  }
}
$font.Dispose()
