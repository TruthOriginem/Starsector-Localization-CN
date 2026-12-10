param(
    [Parameter(Mandatory)][string]$Core,
    [Parameter(Mandatory)][string]$Layer,
    [Parameter(Mandatory)][string]$Logs
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
# Reuse the repository's headless parser bootstrap. Do not launch the game or run rules' scripts.
$Core = (Resolve-Path -LiteralPath $Core).Path
$rc8 = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../game data')).Path
$localized = (Resolve-Path -LiteralPath (Join-Path $Layer 'overlay')).Path
foreach ($root in @($Core, $rc8, $localized)) {
    if (!(Test-Path -LiteralPath (Join-Path $root 'data/campaign/rules.csv') -PathType Leaf)) {
        throw "Missing rules.csv in $root"
    }
}
$Logs = [IO.Path]::GetFullPath($Logs)
$temp = (Resolve-Path -LiteralPath $env:TEMP).Path
$relative = [IO.Path]::GetRelativePath($temp, $Logs)
if ($relative -eq '.' -or $relative -match '^\.\.($|[\\/])' -or [IO.Path]::IsPathRooted($relative) -or (Test-Path -LiteralPath $Logs)) {
    throw 'Logs must point to a new directory under TEMP.'
}
foreach ($inputRoot in @($Core, $rc8, (Split-Path $localized -Parent))) {
    $relative = [IO.Path]::GetRelativePath($inputRoot, $Logs)
    if ($relative -notmatch '^\.\.($|[\\/])' -and ![IO.Path]::IsPathRooted($relative)) {
        throw 'Logs must be outside the input trees.'
    }
}
$java = Join-Path (Split-Path $Core -Parent) 'jre/bin/java.exe'
$classes = Join-Path $Logs 'classes'
New-Item -ItemType Directory -Path $classes | Out-Null
& javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -d $classes -cp "$Core/*" `
    (Join-Path $PSScriptRoot 'VerifyAddTextSmall.java') (Join-Path $PSScriptRoot 'VerifyWreckOpen.java')
$expected = $null
Push-Location $Logs
try {
    foreach ($entry in @(
        @('rc8', $rc8, 'rc8', "$rc8/*;$Core/*"),
        @('rc9', $Core, 'en', "$Core/*"),
        @('localized', $localized, 'zh', "$Core/*")
    )) {
        $name, $data, $language, $jars = $entry
        $log = Join-Path $Logs "native-$name.log"
        & $java '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -Xmx720m `
            -cp "$classes;$jars" VerifyWreckOpen $data $language *> $log
        $trace = @(Get-Content -LiteralPath $log -Encoding utf8 | Where-Object { $_ -cmatch '^[A-Z_]+ salvage=(true|false) explored=(true|false) -> ' })
        $pass = Get-Content -LiteralPath $log -Encoding utf8 -Tail 1
        if ($trace.Count -ne 28 -or $pass -cne 'PASS: seven winners and 21 negative gates; parsed body and action IDs; no scripts executed') {
            throw "Missing rule selection coverage: $log"
        }
        $canonical = $trace -join "`n"
        if ($null -eq $expected) {
            $expected = $canonical
        } elseif ($canonical -cne $expected) {
            throw "Differences in native winners or fallbacks: $log"
        }
    }
} finally {
    Pop-Location
}
$expected | Set-Content -LiteralPath (Join-Path $Logs 'compare.log') -Encoding utf8
'PASS: all 28 selected/fallback IDs identical across three inputs'
