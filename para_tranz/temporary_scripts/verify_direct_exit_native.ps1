param(
    [Parameter(Mandatory)][string]$Core,
    [Parameter(Mandatory)][string]$ReviewedJars,
    [Parameter(Mandatory)][string]$Baseline,
    [Parameter(Mandatory)][string]$Candidate,
    [Parameter(Mandatory)][string]$Logs
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

$Core = (Resolve-Path -LiteralPath $Core).Path
$ReviewedJars = (Resolve-Path -LiteralPath $ReviewedJars).Path
$Baseline = (Resolve-Path -LiteralPath $Baseline).Path
$Candidate = (Resolve-Path -LiteralPath $Candidate).Path
$Witness = (Resolve-Path -LiteralPath (Join-Path $Candidate 'native-witness.json')).Path
$RepoVerifyAddTextSmall = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'VerifyAddTextSmall.java')).Path
$ProbeJava = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot 'VerifyDirectExitSeedsRc9.java')).Path

$Logs = [IO.Path]::GetFullPath($Logs)
$temp = (Resolve-Path -LiteralPath $env:TEMP).Path
$relative = [IO.Path]::GetRelativePath($temp, $Logs)
if ($relative -eq '.' -or $relative -match '^\.\.($|[\\/])' -or [IO.Path]::IsPathRooted($relative)) {
    throw 'Logs must point under TEMP.'
}
if (Test-Path -LiteralPath $Logs) { throw 'Logs directory already exists' }
New-Item -ItemType Directory -Path $Logs | Out-Null

$java = Join-Path (Split-Path $Core -Parent) 'jre/bin/java.exe'
$jars = @('starfarer_obf.jar', 'starfarer.api.jar', 'fs.common_obf.jar', 'fs.sound_obf.jar')
$patched = @($jars | ForEach-Object { (Resolve-Path -LiteralPath (Join-Path $ReviewedJars $_)).Path })
$classes = Join-Path $Logs 'classes'
New-Item -ItemType Directory -Path $classes | Out-Null

$logging = Join-Path $Logs 'log4j.properties'
'log4j.rootLogger=OFF' | Set-Content -LiteralPath $logging -Encoding ASCII
$logUri = ([uri]$logging).AbsoluteUri

javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp "$Core/*" -d $classes $RepoVerifyAddTextSmall $ProbeJava

$inputs = [ordered]@{
    stock     = Join-Path $Core 'data/campaign/rules.csv'
    baseline  = Join-Path $Baseline 'overlay/data/campaign/rules.csv'
    candidate = Join-Path $Candidate 'overlay/data/campaign/rules.csv'
}

Push-Location $Logs
try {
    foreach ($mode in $inputs.Keys) {
        $root = Join-Path $Logs "input-$mode"
        $campaign = Join-Path $root 'data/campaign'
        New-Item -ItemType Directory -Path $campaign | Out-Null
        Copy-Item -LiteralPath $inputs[$mode] -Destination (Join-Path $campaign 'rules.csv')

        $cp = if ($mode -eq 'stock') { "$classes;$Core/*" } else { "$classes;" + ($patched -join ';') + ";$Core/*" }
        $obf, $api = if ($mode -eq 'stock') { $jars[0..1] | ForEach-Object { Join-Path $Core $_ } } else { $patched[0..1] }
        $log = Join-Path $Logs "native-$mode.log"
        $prevErr = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & $java '-Dfile.encoding=UTF-8' "-Dlog4j.configuration=$logUri" "-Djava.library.path=$Core/native/windows" `
            --enable-preview -noverify -Xmx700m -cp $cp VerifyDirectExitSeedsRc9 `
            $mode $root $Witness (Join-Path $Logs "trace-$mode.json") (Join-Path $Logs "bodies-$mode.json") $obf $api *> $log
        $exitCode = $LASTEXITCODE
        $ErrorActionPreference = $prevErr
        if ($exitCode -ne 0) {
            Get-Content -LiteralPath $log -Encoding UTF8 -Tail 40 | Write-Host
            throw "VerifyDirectExitSeedsRc9 ($mode) failed with exit code $exitCode"
        }
        Get-Content -LiteralPath $log -Encoding UTF8 -Tail 1 | Write-Host
    }

    $tStock = Get-Content -LiteralPath (Join-Path $Logs 'trace-stock.json') -Encoding UTF8 -Raw
    $tBase = Get-Content -LiteralPath (Join-Path $Logs 'trace-baseline.json') -Encoding UTF8 -Raw
    $tCand = Get-Content -LiteralPath (Join-Path $Logs 'trace-candidate.json') -Encoding UTF8 -Raw
    if ($tStock -cne $tBase -or $tBase -cne $tCand) {
        throw "Control traces differ across stock/baseline/candidate in $Logs"
    }

    $bStock = Get-Content -LiteralPath (Join-Path $Logs 'bodies-stock.json') -Encoding UTF8 -Raw
    $bBase = Get-Content -LiteralPath (Join-Path $Logs 'bodies-baseline.json') -Encoding UTF8 -Raw
    $bCand = Get-Content -LiteralPath (Join-Path $Logs 'bodies-candidate.json') -Encoding UTF8 -Raw
    if ($bStock -cne $bBase) { throw "Stock and baseline rendered bodies differ in $Logs" }
    if ($bBase -ceq $bCand) { throw "Baseline and candidate rendered bodies did not localize in $Logs" }

    $events = (ConvertFrom-Json -InputObject $tCand).Count
    Write-Host "PASS: $events identical RC9 native control events across stock, baseline, and candidate; 3 approved bodies localized, 1 held seed preserved in English."
} finally {
    Pop-Location
}
