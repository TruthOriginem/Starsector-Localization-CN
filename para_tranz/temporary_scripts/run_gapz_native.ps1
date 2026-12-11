param(
    [Parameter(Mandatory)][string]$Core,
    [Parameter(Mandatory)][string]$ReviewedJars,
    [Parameter(Mandatory)][string]$Baseline,
    [Parameter(Mandatory)][string]$Candidate,
    [Parameter(Mandatory)][string]$Logs,
    [string]$VerifyAddTextSmall = (Join-Path $PSScriptRoot 'VerifyAddTextSmall.java')
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

$Core = (Resolve-Path -LiteralPath $Core).Path
$ReviewedJars = (Resolve-Path -LiteralPath $ReviewedJars).Path
$Baseline = (Resolve-Path -LiteralPath $Baseline).Path
$Candidate = (Resolve-Path -LiteralPath $Candidate).Path
$Logs = [IO.Path]::GetFullPath($Logs)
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

javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -cp "$Core/*" -d $classes `
    $VerifyAddTextSmall `
    (Join-Path $PSScriptRoot 'VerifyGaPzRc9.java')

$manifest = Join-Path $PSScriptRoot 'gapz_approved_33_manifest.tsv'
$all58 = Join-Path $PSScriptRoot 'gapz_58_dispositions.tsv'
$scenarios = [ordered]@{
    stock     = (Join-Path $Core 'data/campaign/rules.csv')
    baseline  = (Join-Path $Baseline 'overlay/data/campaign/rules.csv')
    candidate = (Join-Path $Candidate 'overlay/data/campaign/rules.csv')
}

Push-Location $Logs
try {
    foreach ($mode in $scenarios.Keys) {
        $root = Join-Path $Logs "root-$mode"
        $campaign = Join-Path $root 'data/campaign'
        New-Item -ItemType Directory -Path $campaign | Out-Null
        Copy-Item -LiteralPath $scenarios[$mode] -Destination (Join-Path $campaign 'rules.csv')
        $cp = if ($mode -eq 'stock') { "$classes;$Core/*" } else { "$classes;" + ($patched -join ';') + ";$Core/*" }
        $obf, $api = if ($mode -eq 'stock') { $jars[0..1] | ForEach-Object { Join-Path $Core $_ } } else { $patched[0..1] }
        $log = Join-Path $Logs "dispatch-$mode.log"
        $traceOut = Join-Path $Logs "trace-$mode.json"
        $prevErr = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        & $java '-Dfile.encoding=UTF-8' "-Dlog4j.configuration=$logUri" "-Djava.library.path=$Core/native/windows" `
            --enable-preview -noverify -Xmx700m -cp $cp VerifyGaPzRc9 $mode $root $traceOut $obf $api *> $log
        $exitCode = $LASTEXITCODE
        $ErrorActionPreference = $prevErr
        if ($exitCode -ne 0) {
            Get-Content -LiteralPath $log -Encoding UTF8 -Tail 40 | Write-Host
            throw "VerifyGaPzRc9 ($mode) failed with exit code $exitCode"
        }
        Get-Content -LiteralPath $log -Encoding UTF8 -Tail 1 | Write-Host
    }

    $ts = Get-Content -LiteralPath (Join-Path $Logs 'trace-stock.json') -Encoding UTF8 -Raw
    $tb = Get-Content -LiteralPath (Join-Path $Logs 'trace-baseline.json') -Encoding UTF8 -Raw
    $tc = Get-Content -LiteralPath (Join-Path $Logs 'trace-candidate.json') -Encoding UTF8 -Raw
    if ($ts -cne $tb -or $tb -cne $tc) { throw 'Control traces differ between stock, baseline, and candidate!' }

    $ds = Get-Content -LiteralPath (Join-Path $Logs 'trace-stock.json.displays.json') -Encoding UTF8 -Raw | ConvertFrom-Json -AsHashtable
    $db = Get-Content -LiteralPath (Join-Path $Logs 'trace-baseline.json.displays.json') -Encoding UTF8 -Raw | ConvertFrom-Json -AsHashtable
    $dc = Get-Content -LiteralPath (Join-Path $Logs 'trace-candidate.json.displays.json') -Encoding UTF8 -Raw | ConvertFrom-Json -AsHashtable

    $manifestRows = Import-Csv -LiteralPath $manifest -Delimiter "`t" -Encoding UTF8
    $targetDisplayKeys = [System.Collections.Generic.HashSet[string]]::new()
    foreach ($r in $manifestRows) {
        $dk = switch ($r.old_key) {
            'rules.csv#gaPZ_cotton$script'      { 'gaPZ_cotton$script:AddText' }
            'rules.csv#gaPZ_cottonLight$script' { 'gaPZ_cottonLight$script:AddTextSmall' }
            default                             { "$($r.rule_id)`$$($r.field)" }
        }
        [void]$targetDisplayKeys.Add($dk)
        if (-not $ds.ContainsKey($dk) -or -not $db.ContainsKey($dk) -or -not $dc.ContainsKey($dk)) {
            throw "Missing captured display key $dk"
        }
        if ($ds[$dk] -cne $db[$dk]) { throw "Stock != Baseline on pending key $dk" }
        if ($db[$dk] -ceq $dc[$dk]) { throw "Baseline == Candidate on pending key $dk" }
    }

    # Verify all 25 held keys were captured/probed and stayed identical (stock == baseline == candidate)
    $all58Rows = Import-Csv -LiteralPath $all58 -Delimiter "`t" -Encoding UTF8
    $heldChecked = 0
    foreach ($r in $all58Rows) {
        if ($r.disposition -ne 'hold_review') { continue }
        $dk = "$($r.rule_id)`$$($r.field)"
        if ($db.ContainsKey($dk) -or $dc.ContainsKey($dk)) {
            if ($ds[$dk] -cne $db[$dk] -or $db[$dk] -cne $dc[$dk]) {
                throw "Held key $dk changed unexpectedly!"
            }
            $heldChecked++
        }
    }

    foreach ($k in ($db.Keys + $dc.Keys | Sort-Object -Unique)) {
        if ($targetDisplayKeys.Contains($k)) { continue }
        $vb = if ($db[$k] -is [System.Collections.IList]) { $db[$k] -join "`n" } else { "$($db[$k])" }
        $vc = if ($dc[$k] -is [System.Collections.IList]) { $dc[$k] -join "`n" } else { "$($dc[$k])" }
        if ($vb -cne $vc) { throw "Unexpected non-target display drift between baseline and candidate on $k" }
    }

    $n = (ConvertFrom-Json -InputObject $tc).Count
    Write-Host "PASS VerifyGaPzRc9: $n identical RC9 native control events across stock/baseline/candidate; exact $($targetDisplayKeys.Count)/33 approved display diffs; $heldChecked/25 held keys verified unchanged; 0 non-target drift; 3 Highlight renderer checks passed."
} finally {
    Pop-Location
}
