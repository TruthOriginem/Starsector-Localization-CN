param(
    [Parameter(Mandatory)][string]$Core,
    [Parameter(Mandatory)][string]$ReviewedJars,
    [Parameter(Mandatory)][string]$Baseline,
    [Parameter(Mandatory)][string]$Logs
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$Core = (Resolve-Path -LiteralPath $Core).Path
$ReviewedJars = (Resolve-Path -LiteralPath $ReviewedJars).Path
$Baseline = (Resolve-Path -LiteralPath $Baseline).Path
if (Test-Path -LiteralPath $Logs) { throw 'Logs directory already exists' }
New-Item -ItemType Directory -Path $Logs | Out-Null
$Logs = (Resolve-Path -LiteralPath $Logs).Path
$classes = Join-Path $Logs 'classes'
New-Item -ItemType Directory -Path $classes | Out-Null
$jars = @('starfarer.api.jar', 'starfarer_obf.jar', 'fs.common_obf.jar', 'fs.sound_obf.jar') | ForEach-Object { (Resolve-Path -LiteralPath (Join-Path $ReviewedJars $_)).Path }
$reviewedCp = "$classes;" + ($jars -join ';') + ";$Core/*"
$stockCp = "$classes;$Core/*"
& javac '-J-Dfile.encoding=UTF-8' --release 17 -encoding UTF-8 -cp $reviewedCp -d $classes (Join-Path $PSScriptRoot 'VerifyCadenGreetings.java')
$java = Join-Path (Split-Path $Core -Parent) 'jre/bin/java.exe'
foreach ($mode in @('stock', 'baseline', 'candidate')) {
    $root = Join-Path $Logs "input-$mode"
    $dir = Join-Path $root 'data/campaign'
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    $src = if ($mode -eq 'stock') { Join-Path $Core 'data/campaign/rules.csv' } else { Join-Path $Baseline 'overlay/data/campaign/rules.csv' }
    Copy-Item -LiteralPath $src -Destination (Join-Path $dir 'rules.csv')
    $cp = if ($mode -eq 'stock') { $stockCp } else { $reviewedCp }
    $out = Join-Path $Logs "native-$mode.json"
    & $java '-Dfile.encoding=UTF-8' '-Djava.awt.headless=true' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -Xmx720m -cp $cp VerifyCadenGreetings $mode $root $out $ReviewedJars $Core *> (Join-Path $Logs "native-$mode.log")
    if ($LASTEXITCODE -ne 0) { throw "Caden probe failed: $mode" }
    Get-Content -Encoding UTF8 (Join-Path $Logs "native-$mode.log") -Tail 1
}
python -X utf8 (Join-Path $PSScriptRoot 'verify_caden_native.py') $Logs
