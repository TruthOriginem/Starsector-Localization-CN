param(
    [Parameter(Mandatory)][string]$Core,
    [Parameter(Mandatory)][string]$ReviewedJars,
    [Parameter(Mandatory)][string]$Baseline,
    [Parameter(Mandatory)][string]$Layer,
    [Parameter(Mandatory)][string]$Logs,
    [string]$VerifyAddTextSmall = (Join-Path $PSScriptRoot 'VerifyAddTextSmall.java')
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

$Core = (Resolve-Path -LiteralPath $Core).Path
$ReviewedJars = (Resolve-Path -LiteralPath $ReviewedJars).Path
$Baseline = (Resolve-Path -LiteralPath $Baseline).Path
$Layer = (Resolve-Path -LiteralPath $Layer).Path
$CandidateCsv = (Resolve-Path -LiteralPath (Join-Path $Layer 'overlay/data/campaign/rules.csv')).Path
$CandidateManifest = (Resolve-Path -LiteralPath (Join-Path $Layer 'reused-retired-manifest.json')).Path
$Rc8HireBucketCsv = (Resolve-Path -LiteralPath (Join-Path $Layer 'rc8-hire-bucket.csv')).Path

$Logs = [IO.Path]::GetFullPath($Logs)
$temp = (Resolve-Path -LiteralPath $env:TEMP).Path
$relative = [IO.Path]::GetRelativePath($temp, $Logs)
if ($relative -eq '.' -or $relative -match '^\.\.($|[\\/])' -or [IO.Path]::IsPathRooted($relative) -or (Test-Path -LiteralPath $Logs)) {
    throw 'Logs must point to a new directory under TEMP.'
}

$java = Join-Path (Split-Path $Core -Parent) 'jre/bin/java.exe'
$jars = @('starfarer_obf.jar', 'starfarer.api.jar', 'fs.common_obf.jar', 'fs.sound_obf.jar')
$patched = @($jars | ForEach-Object { (Resolve-Path -LiteralPath (Join-Path $ReviewedJars $_)).Path })
$classes = Join-Path $Logs 'classes'
New-Item -ItemType Directory -Path $classes | Out-Null

$logging = Join-Path $Logs 'log4j.properties'
'log4j.rootLogger=OFF' | Set-Content -LiteralPath $logging -Encoding ASCII
$logUri = ([uri]$logging).AbsoluteUri

$VerifyAddTextSmall = (Resolve-Path -LiteralPath $VerifyAddTextSmall).Path
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp "$Core/*" -d $classes `
    $VerifyAddTextSmall `
    (Join-Path $PSScriptRoot 'VerifyOfficerRetiredPublishers.java') `
    (Join-Path $PSScriptRoot 'VerifyOmeNonBody8Keys.java')

Push-Location $Logs
try {
    $retiredInputs = [ordered]@{
        historical = $Rc8HireBucketCsv
        stock      = (Join-Path $Core 'data/campaign/rules.csv')
        baseline   = $CandidateCsv
    }
    foreach ($scenario in $retiredInputs.Keys) {
        $root = Join-Path $Logs "retired-$scenario"
        $campaign = Join-Path $root 'data/campaign'
        New-Item -ItemType Directory -Path $campaign | Out-Null
        Copy-Item -LiteralPath $retiredInputs[$scenario] -Destination (Join-Path $campaign 'rules.csv')
        $cp = if ($scenario -ne 'baseline') { "$classes;$Core/*" } else { "$classes;" + ($patched -join ';') + ";$Core/*" }
        $obf, $api = if ($scenario -ne 'baseline') { $jars[0..1] | ForEach-Object { Join-Path $Core $_ } } else { $patched[0..1] }
        $log = Join-Path $Logs "retired-$scenario.log"
        $prevErr = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & $java '-Dfile.encoding=UTF-8' "-Dlog4j.configuration=$logUri" "-Djava.library.path=$Core/native/windows" `
            --enable-preview -noverify -Xmx700m -cp $cp VerifyOfficerRetiredPublishers $scenario $root $CandidateManifest (Join-Path $Logs "retired-trace-$scenario.json") $obf $api *> $log
        $exitCode = $LASTEXITCODE
        $ErrorActionPreference = $prevErr
        if ($exitCode -ne 0) {
            Get-Content -LiteralPath $log -Encoding UTF8 -Tail 35 | Write-Host
            throw "VerifyOfficerRetiredPublishers ($scenario) failed with exit code $exitCode"
        }
        Get-Content -LiteralPath $log -Encoding UTF8 -Tail 1 | Write-Host
    }
    $rs = Get-Content -LiteralPath (Join-Path $Logs 'retired-trace-stock.json') -Encoding UTF8 -Raw
    $rb = Get-Content -LiteralPath (Join-Path $Logs 'retired-trace-baseline.json') -Encoding UTF8 -Raw
    if ($rs -cne $rb) { throw "Reused retired control traces differ: $Logs" }
    $rn = (ConvertFrom-Json -InputObject $rs).Count
    Write-Host "PASS reused VerifyOfficerRetiredPublishers: $rn identical RC9 native control events."

    $eightInputs = [ordered]@{
        stock     = (Join-Path $Core 'data/campaign/rules.csv')
        candidate = $CandidateCsv
    }
    foreach ($scenario in $eightInputs.Keys) {
        $root = Join-Path $Logs "eight-$scenario"
        $campaign = Join-Path $root 'data/campaign'
        New-Item -ItemType Directory -Path $campaign | Out-Null
        Copy-Item -LiteralPath $eightInputs[$scenario] -Destination (Join-Path $campaign 'rules.csv')
        $cp = if ($scenario -eq 'stock') { "$classes;$Core/*" } else { "$classes;" + ($patched -join ';') + ";$Core/*" }
        $obf, $api = if ($scenario -eq 'stock') { $jars[0..1] | ForEach-Object { Join-Path $Core $_ } } else { $patched[0..1] }
        $log = Join-Path $Logs "eight-$scenario.log"
        $prevErr = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & $java '-Dfile.encoding=UTF-8' "-Dlog4j.configuration=$logUri" "-Djava.library.path=$Core/native/windows" `
            --enable-preview -noverify -Xmx700m -cp $cp VerifyOmeNonBody8Keys $scenario $root $CandidateManifest (Join-Path $Logs "eight-trace-$scenario.json") $obf $api *> $log
        $exitCode = $LASTEXITCODE
        $ErrorActionPreference = $prevErr
        if ($exitCode -ne 0) {
            Get-Content -LiteralPath $log -Encoding UTF8 -Tail 35 | Write-Host
            throw "VerifyOmeNonBody8Keys ($scenario) failed with exit code $exitCode"
        }
        Get-Content -LiteralPath $log -Encoding UTF8 -Tail 1 | Write-Host
    }
    $es = Get-Content -LiteralPath (Join-Path $Logs 'eight-trace-stock.json') -Encoding UTF8 -Raw
    $ec = Get-Content -LiteralPath (Join-Path $Logs 'eight-trace-candidate.json') -Encoding UTF8 -Raw
    if ($es -cne $ec) { throw "8-key native control traces differ: $Logs" }
    $en = (ConvertFrom-Json -InputObject $es).Count
    Write-Host "PASS VerifyOmeNonBody8Keys: $en identical RC9 native control events (stock vs candidate + 4 reviewed jars)."
} finally {
    Pop-Location
}
