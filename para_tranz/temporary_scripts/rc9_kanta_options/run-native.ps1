param([string]$Repo = 'D:\ProjectsLocal\Starsector-Localization-CN')
$ErrorActionPreference='Stop'; $PSNativeCommandUseErrorActionPreference=$true
$d=$PSScriptRoot; $core=Join-Path $env:TEMP 'rc9-cargo-weapon18-a31f1302/stock-rc9/starsector-core'; $java=Join-Path (Split-Path $core -Parent) 'jre/bin/java.exe'
if (Test-Path (Join-Path $d 'candidate')) { throw 'Run in a fresh directory containing the replay files only.' }
Push-Location $Repo
try {
 python -X utf8 (Join-Path $d 'prepare.py')
 New-Item -ItemType Directory -Path (Join-Path $d 'classes') -ErrorAction Stop | Out-Null
 javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -d "$d/classes" -cp "$core/*" "$d/VerifyAddTextSmall.java" "$d/VerifyKantaOptions.java" "$d/VerifyRc9DisplayBodyReadback.java"
 $a=Get-Content "$d/anchors-start.json" -Encoding UTF8 | ConvertFrom-Json
 $j=$a.reviewed
 $jars=@('starfarer_obf.jar','starfarer.api.jar','fs.common_obf.jar','fs.sound_obf.jar') | ForEach-Object { Join-Path $j $_ }
 foreach($p in $jars) { if(-not (Test-Path -LiteralPath $p -PathType Leaf)){throw "Missing reviewed JAR: $p"} }
 $logUri=([System.Uri](Join-Path $d "log4j.properties")).AbsoluteUri
 $stockcp="$d/classes;$core/*"; $reviewcp="$d/classes;$($jars -join ';');$core/*"
 Push-Location $d
 try {
  foreach($x in @(@('stock',$core,$stockcp),@('physical',"$($a.layer)/overlay",$reviewcp),@('candidate',"$d/candidate/overlay",$reviewcp))) {
   & $java '-Dfile.encoding=UTF-8' "-Dlog4j.configuration=$logUri" "-Djava.library.path=$core/native/windows" --enable-preview -noverify -Xmx600m -cp $x[2] VerifyKantaOptions $x[1] *> "$d/$($x[0]).log"
  }
  & $java '-Dfile.encoding=UTF-8' "-Dlog4j.configuration=$logUri" "-Djava.library.path=$core/native/windows" --enable-preview -noverify -Xmx600m -cp $reviewcp VerifyRc9DisplayBodyReadback "$($a.layer)/overlay/data/campaign/rules.csv" "$d/candidate/overlay/data/campaign/rules.csv" "$d/sites.tsv" "$j/starfarer_obf.jar" "$d" *> "$d/readback.log"
  $lines=Get-Content "$d/readback.log" -Encoding UTF8
  if(@($lines | Where-Object {$_ -match '(?i)\bWARN\b|exception|\bERROR\b'}).Count -or $lines[-1] -notmatch '^PASS RC9 .*exactly 2 display field changes\.$') {throw 'native readback failed'}
 } finally { Pop-Location }
 python -X utf8 "$d/verify.py"
 python -X utf8 "$d/anchors.py" end
} finally { Pop-Location }
