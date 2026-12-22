param([Parameter(Mandatory)][string]$Core,[Parameter(Mandatory)][string]$Baseline,[Parameter(Mandatory)][string]$Layer,[Parameter(Mandatory)][string]$Logs)
$ErrorActionPreference='Stop'; $PSNativeCommandUseErrorActionPreference=$true
$core=(Resolve-Path -LiteralPath $Core).Path
$java=Join-Path (Split-Path $core -Parent) 'jre/bin/java.exe'
$logRoot=[IO.Path]::GetFullPath($Logs)
$tempRoot=(Resolve-Path -LiteralPath $env:TEMP).Path
if (-not $logRoot.StartsWith("$tempRoot\", [StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $logRoot)) {throw 'Use a fresh TEMP log directory'}
$classes=Join-Path $logRoot 'classes'
New-Item -ItemType Directory -Path $classes | Out-Null
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -d $classes -cp "$core/*" "$PSScriptRoot/VerifyAddTextSmall.java" "$PSScriptRoot/VerifyHandoffMenu27.java"
$fixture=Join-Path $Layer 'native.json'
$roots=[ordered]@{stock=$core;baseline=(Join-Path $Baseline 'overlay');zh=(Join-Path $Layer 'overlay')}
Push-Location $classes
try {
  foreach($entry in $roots.GetEnumerator()){
    & $java '-Dfile.encoding=UTF-8' "-Djava.library.path=$core/native/windows" --enable-preview -noverify -Xmx600m -cp "$classes;$core/*" VerifyHandoffMenu27 $entry.Value $fixture $entry.Key *> "$logRoot/native-$($entry.Key).log"
  }
} finally { Pop-Location }
$expected=$null; $baseLabels=$null
foreach($entry in $roots.GetEnumerator()){
  $lines=Get-Content -LiteralPath "$logRoot/native-$($entry.Key).log" -Encoding UTF8
  $trace=@($lines | Where-Object { $_ -match '^(TRACE|CONTROL|DIRECT|TIE|PASS) ' })
  $labels=@($lines | Where-Object { $_ -match '^LABELS ' })
  if($trace.Count -ne 1925 -or ($trace | Where-Object { $_ -match '^TRACE ' }).Count -ne 1916 -or ($trace | Where-Object { $_ -match '^CONTROL ' }).Count -ne 2 -or ($trace | Where-Object { $_ -match '^DIRECT ' }).Count -ne 2 -or ($trace | Where-Object { $_ -match '^TIE ' }).Count -ne 4 -or $labels.Count -ne 80 -or $trace[-1] -cne 'PASS 1916 exact traces + 4 tie controls; 27 roots, 18 middle winners, 79 reached leaves + 1 original conditional suppression; 2 intercept and 2 direct bucket controls'){throw "native coverage mismatch: $($entry.Key)"}
  if ($null -eq $expected) {$expected=$trace -join "`n"} elseif (($trace -join "`n") -cne $expected) { throw "native trace differs for $($entry.Key)" }
  if ($entry.Key -eq 'baseline') {$baseLabels=$labels -join "`n"}
  if ($entry.Key -eq 'zh' -and ($labels -join "`n") -cne $baseLabels) {throw 'an unchanged option label or metadata changed'}
}
"PASS stock RC9 vs fixed baseline and merged layer; 80 sets of leaf option labels and metadata identical across baseline and merged. $($trace[-1])" | Tee-Object -FilePath "$logRoot/summary.log"
