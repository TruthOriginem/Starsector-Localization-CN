param(
    [Parameter(Mandatory = $true)][string]$Out,
    [string]$Repo = '',
    [string]$BaselineLayer = '',
    [string]$BaselineAudit = '',
    [switch]$SkipNative
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

if (-not $Repo) {
    $Repo = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
}
$tempRoot = [System.IO.Path]::GetFullPath($env:TEMP).TrimEnd('\') + '\'
$resolvedOut = [System.IO.Path]::GetFullPath($Out)
if (-not $resolvedOut.StartsWith($tempRoot, [StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $resolvedOut)) {
    throw 'Output must be a new non-existent directory under TEMP'
}

New-Item -ItemType Directory -Path $resolvedOut | Out-Null
$localAssets = @(
    'rows.json',
    'manifest.tsv',
    'sites.tsv',
    'log4j.properties',
    'prepare.py',
    'diff.py',
    'verify-receipts.py',
    'verify.py',
    'VerifyLppVolturnShrineRc9.java'
)
foreach ($name in $localAssets) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination $resolvedOut
}
$sharedDir = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
foreach ($name in @('VerifyAddTextSmall.java', 'VerifyRc9DisplayBodyReadback.java')) {
    Copy-Item -LiteralPath (Join-Path $sharedDir $name) -Destination $resolvedOut
}

$d = (Resolve-Path $resolvedOut).Path
$projectDir = Join-Path $Repo 'para_tranz'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = $Repo

Push-Location $Repo
try {
    if ($BaselineLayer -or $BaselineAudit) {
        if (-not ($BaselineLayer -and $BaselineAudit)) {
            throw 'BaselineLayer and BaselineAudit must be specified together'
        }
        uv --project $projectDir run --locked python -X utf8 "$d/prepare.py" --baseline-layer $BaselineLayer --baseline-audit $BaselineAudit
    } else {
        uv --project $projectDir run --locked python -X utf8 "$d/prepare.py"
    }
    uv --project $projectDir run --locked python -X utf8 "$d/diff.py"
    $a = Get-Content "$d/anchors.json" -Encoding UTF8 | ConvertFrom-Json
    uv --project $projectDir run --locked python -X utf8 -m para_tranz.temporary_scripts.audit_rc9_data_dispositions --inventory $a.inventory --layer "$d/candidate" --stock $a.stock --output "$d/audit-simulated"

    if (-not $SkipNative) {
        New-Item -ItemType Directory "$d/classes" | Out-Null
        javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -d "$d/classes" -cp "$($a.core)/*" "$d/VerifyAddTextSmall.java" "$d/VerifyLppVolturnShrineRc9.java" "$d/VerifyRc9DisplayBodyReadback.java"
        $java = Join-Path (Split-Path $a.core -Parent) 'jre/bin/java.exe'
        $jars = @('starfarer_obf.jar', 'starfarer.api.jar', 'fs.common_obf.jar', 'fs.sound_obf.jar') | ForEach-Object { Join-Path $a.reviewed $_ }
        $uri = ([uri]"$d/log4j.properties").AbsoluteUri
        $nativeLib = "-Djava.library.path=$($a.core)/native/windows"
        $reviewcp = "$d/classes;$($jars -join ';');$($a.core)/*"
        $stockcp = "$d/classes;$($a.core)/*"
        Push-Location $d
        try {
            $runs = @(
                @('stock', $a.core, $stockcp, (Join-Path $a.core 'starfarer_obf.jar'), (Join-Path $a.core 'starfarer.api.jar')),
                @('baseline', "$($a.layer)/overlay", $reviewcp, $jars[0], $jars[1]),
                @('candidate', "$d/candidate/overlay", $reviewcp, $jars[0], $jars[1])
            )
            foreach ($run in $runs) {
                & $java '-Dfile.encoding=UTF-8' "-Dlog4j.configuration=$uri" $nativeLib --enable-preview -noverify -Xmx600m -cp $run[2] VerifyLppVolturnShrineRc9 $run[0] $run[1] "$d/manifest.tsv" "$d/trace-$($run[0]).json" $run[3] $run[4] *> "$d/gate-$($run[0]).log"
            }
            $readbacks = @(
                @('native-readback.log', "$($a.layer)/overlay/data/campaign/rules.csv", "$d/candidate/overlay/data/campaign/rules.csv", "$d/sites.tsv", "$d/scratch"),
                @('native-stock-baseline.log', $a.stock, "$($a.layer)/overlay/data/campaign/rules.csv", "$d/stock-baseline-sites.tsv", "$d/scratch-stock-baseline"),
                @('native-stock-candidate.log', $a.stock, "$d/candidate/overlay/data/campaign/rules.csv", "$d/stock-candidate-sites.tsv", "$d/scratch-stock-candidate")
            )
            foreach ($rb in $readbacks) {
                & $java '-Dfile.encoding=UTF-8' "-Dlog4j.configuration=$uri" $nativeLib --enable-preview -noverify -Xmx600m -cp $reviewcp VerifyRc9DisplayBodyReadback $rb[1] $rb[2] $rb[3] $jars[0] $rb[4] *> "$d/$($rb[0])"
            }
        } finally {
            Pop-Location
        }
    }

    uv --project $projectDir run --locked python -X utf8 "$d/verify-receipts.py"
    if ($SkipNative) {
        uv --project $projectDir run --locked python -X utf8 "$d/verify.py" --skip-native
    } else {
        uv --project $projectDir run --locked python -X utf8 "$d/verify.py"
    }
} finally {
    Pop-Location
}
