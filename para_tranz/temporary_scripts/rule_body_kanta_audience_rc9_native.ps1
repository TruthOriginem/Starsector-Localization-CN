param(
    [Parameter(Mandatory)][string]$Core,
    [Parameter(Mandatory)][string]$Baseline,
    [Parameter(Mandatory)][string]$Layer,
    [Parameter(Mandatory)][string]$Logs
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$Core = (Resolve-Path -LiteralPath $Core).Path
$Baseline = (Resolve-Path -LiteralPath $Baseline).Path
$Layer = (Resolve-Path -LiteralPath $Layer).Path
$fixture = (Resolve-Path -LiteralPath (Join-Path $Layer 'native.json')).Path
$Logs = [IO.Path]::GetFullPath($Logs)
$relative = [IO.Path]::GetRelativePath((Resolve-Path -LiteralPath $env:TEMP).Path, $Logs)
if ($relative -eq '.' -or $relative -match '^\.\.($|[\\/])' -or [IO.Path]::IsPathRooted($relative) -or (Test-Path -LiteralPath $Logs)) {
    throw 'Logs must point to a new directory under TEMP.'
}
$classes = Join-Path $Logs 'classes'
New-Item -ItemType Directory -Path $classes | Out-Null
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -d $classes -cp "$Core/*" `
    (Join-Path $PSScriptRoot 'VerifyAddTextSmall.java') (Join-Path $PSScriptRoot 'VerifyKantaAudience.java')
$java = Join-Path (Split-Path $Core -Parent) 'jre/bin/java.exe'
$roots = [ordered]@{stock = $Core; baseline = (Join-Path $Baseline 'overlay'); localized = (Join-Path $Layer 'overlay')}
$expected = $null
Push-Location $Logs
try {
    foreach ($entry in $roots.GetEnumerator()) {
        $lang = if ($entry.Key -eq 'localized') { 'zh' } else { 'en' }
        $log = Join-Path $Logs "native-$($entry.Key).log"
        & $java '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -Xmx600m `
            -cp "$classes;$Core/*" VerifyKantaAudience $entry.Value $fixture $lang *> $log
        $trace = @(Get-Content -LiteralPath $log -Encoding UTF8 | Where-Object { $_ -match '^(BUCKET|TRACE|PASS) ' })
        if ($trace.Count -ne 31 -or $trace[-1] -cne 'PASS 26 first/return traces with full native buckets') {
            throw "Missing trace coverage in $log"
        }
        $canonical = $trace -join "`n"
        if ($null -eq $expected) {
            $expected = $canonical
        } elseif ($canonical -cne $expected) {
            throw "Stock, baseline and localized traces differ: $log"
        }
    }
} finally {
    Pop-Location
}
$expected | Set-Content -LiteralPath (Join-Path $Logs 'compare.log') -Encoding utf8
$trace[-1]
