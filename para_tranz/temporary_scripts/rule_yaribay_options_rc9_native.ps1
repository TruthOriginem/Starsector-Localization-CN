[CmdletBinding()]
param(
    [Parameter(Mandatory)][string] $Core,
    [Parameter(Mandatory)][string] $ReviewedJars,
    [Parameter(Mandatory)][string] $BaselineCsv,
    [Parameter(Mandatory)][string] $OverlayCsv,
    [string] $Manifest = (Join-Path $PSScriptRoot "rule_yaribay_options_rc9.json")
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$Core, $ReviewedJars, $BaselineCsv, $OverlayCsv, $Manifest = @(
    $Core, $ReviewedJars, $BaselineCsv, $OverlayCsv, $Manifest | ForEach-Object { (Resolve-Path -LiteralPath $_).Path }
)
$Java = Join-Path (Split-Path $Core) 'jre/bin/java.exe'
$jars = @('starfarer_obf.jar', 'starfarer.api.jar', 'fs.common_obf.jar', 'fs.sound_obf.jar')
$patched = @($jars | ForEach-Object { (Resolve-Path -LiteralPath (Join-Path $ReviewedJars $_)).Path })
$run = Join-Path ([IO.Path]::GetTempPath()) ('rc9-yaribay-replay-' + [guid]::NewGuid().ToString('N'))
$classes = Join-Path $run 'classes'
New-Item -ItemType Directory -Path $classes | Out-Null
Write-Host "Run folder: $run"
$manifestCopy = Join-Path $run 'manifest.json'
Copy-Item -LiteralPath $Manifest -Destination $manifestCopy
$logging = Join-Path $run 'log4j.properties'
'log4j.rootLogger=OFF' | Set-Content -LiteralPath $logging -Encoding ASCII
$logUri = ([uri]$logging).AbsoluteUri
$inputs = [ordered]@{
    stock = (Join-Path $Core 'data/campaign/rules.csv')
    baseline = $BaselineCsv
    overlay = $OverlayCsv
}
$stockCp = "$classes;$Core/*"
$reviewedCp = "$classes;" + ($patched -join ';') + ";$Core/*"
Push-Location $run
try {
    & javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp "$Core/*" -d $classes `
        (Join-Path $PSScriptRoot 'VerifyAddTextSmall.java') (Join-Path $PSScriptRoot 'VerifyYaribayOrphans.java')
    if ($LASTEXITCODE -ne 0) { throw "javac exit $LASTEXITCODE" }
    foreach ($scenario in $inputs.Keys) {
        $root = Join-Path $run "input-$scenario"
        $campaign = Join-Path $root 'data/campaign'
        New-Item -ItemType Directory -Path $campaign | Out-Null
        Copy-Item -LiteralPath $inputs[$scenario] -Destination (Join-Path $campaign 'rules.csv')
        $cp = if ($scenario -eq 'stock') { $stockCp } else { $reviewedCp }
        $jar = if ($scenario -eq 'stock') { Join-Path $Core $jars[0] } else { $patched[0] }
        $log = Join-Path $run "$scenario.log"
        & $Java '-Dfile.encoding=UTF-8' "-Dlog4j.configuration=$logUri" "-Djava.library.path=$Core/native/windows" `
            --enable-preview -noverify -Xmx700m -cp $cp VerifyYaribayOrphans $scenario $root $manifestCopy $run $jar *> $log
        if ($LASTEXITCODE -ne 0) {
            Get-Content -LiteralPath $log -Encoding UTF8 -Tail 24 | Write-Host
            throw "RC9 $scenario JVM exit $LASTEXITCODE"
        }
        Get-Content -LiteralPath $log -Encoding UTF8 -Tail 1 | Write-Host
    }
    $trace = @('stock', 'baseline', 'overlay' | ForEach-Object {
        Get-Content -LiteralPath (Join-Path $run "trace-$_.json") -Encoding UTF8 -Raw
    })
    $displays = @('stock', 'baseline', 'overlay' | ForEach-Object {
        Get-Content -LiteralPath (Join-Path $run "displays-$_.json") -Encoding UTF8 -Raw
    })
    if ($trace[0] -cne $trace[1] -or $trace[1] -cne $trace[2]) { throw "Control traces differ: $run" }
    $buckets = @('stock', 'baseline', 'overlay' | ForEach-Object {
        Get-Content -LiteralPath (Join-Path $run "buckets-$_.json") -Encoding UTF8 -Raw
    })
    if ($buckets[0] -cne $buckets[1] -or $buckets[1] -cne $buckets[2]) { throw "Rule bucket order differs: $run" }
    if ($displays[0] -cne $displays[1] -or $displays[1] -ceq $displays[2]) { throw "Expected display regression: $run" }
    $n = (ConvertFrom-Json -InputObject $trace[0]).Count
    Write-Host "PASS: $n equal control events in stock/baseline/overlay; two localized Yaribay caption payloads."
} finally {
    Pop-Location
}
