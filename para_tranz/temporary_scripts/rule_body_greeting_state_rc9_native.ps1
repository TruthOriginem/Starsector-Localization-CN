param(
    [Parameter(Mandatory)][ValidateSet('state', 'followup')][string]$Batch,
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
$fixture = (Resolve-Path -LiteralPath (Join-Path $Layer 'native-fixture.json')).Path
$Logs = [IO.Path]::GetFullPath($Logs)
$temp = (Resolve-Path -LiteralPath $env:TEMP).Path
$relative = [IO.Path]::GetRelativePath($temp, $Logs)
if ($relative -eq '.' -or $relative -match '^\.\.($|[\\/])' -or [IO.Path]::IsPathRooted($relative) -or (Test-Path -LiteralPath $Logs)) {
    throw 'Logs must point to a new directory under TEMP.'
}
$class = if ($Batch -eq 'state') { 'VerifyGreetingStateRc9' } else { 'VerifyGreetingFollowupRc9' }
$java = Join-Path (Split-Path $Core -Parent) 'jre/bin/java.exe'
$classes = Join-Path $Logs 'classes'
New-Item -ItemType Directory -Path $classes | Out-Null
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -d $classes -cp "$Core/*" `
    (Join-Path $PSScriptRoot 'VerifyAddTextSmall.java') (Join-Path $PSScriptRoot "$class.java")
$roots = [ordered]@{stock = $Core; baseline = (Join-Path $Baseline 'overlay'); localized = (Join-Path $Layer 'overlay')}
$expected = $null
Push-Location $Logs
try {
    foreach ($entry in $roots.GetEnumerator()) {
        $lang = if ($entry.Key -eq 'localized') { 'zh' } else { 'en' }
        $log = Join-Path $Logs "native-$($entry.Key).log"
        & $java '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -Xmx600m `
            -cp "$classes;$Core/*" $class $entry.Value $fixture $lang *> $log
        $trace = @(Get-Content -LiteralPath $log -Encoding UTF8 | Where-Object { $_ -match '^(TRACE|NEGATIVE|CONTROL|PASS) ' })
        if ($Batch -eq 'state') {
            if ($trace.Count -ne 5 -or $trace[-1] -notmatch '^PASS three positive cases; five negative/near-neighbor cases; 9 alternatives; native full 185-candidate bucket$') {
                throw "Missing state/control coverage in $log"
            }
        } elseif ($trace.Count -ne 795 -or $trace[-1] -notmatch '^PASS 6 display callbacks; 10 alternatives; 788 native controls in four ordered buckets$') {
            throw "Missing display/control coverage in $log"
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
