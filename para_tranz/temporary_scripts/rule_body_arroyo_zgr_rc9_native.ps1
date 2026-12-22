param(
    [Parameter(Mandatory)][string]$Core,
    [Parameter(Mandatory)][string]$Baseline,
    [Parameter(Mandatory)][string]$Layer,
    [Parameter(Mandatory)][string]$Logs
)
$ErrorActionPreference='Stop'; $PSNativeCommandUseErrorActionPreference=$true
$paths = @{}
foreach ($k in 'Core','Baseline','Layer') {$paths[$k] = (Resolve-Path -LiteralPath (Get-Variable $k -ValueOnly)).Path}
$Logs = [IO.Path]::GetFullPath($Logs)
$rel = [IO.Path]::GetRelativePath((Resolve-Path -LiteralPath $env:TEMP).Path,$Logs)
if ($rel -eq '.' -or $rel -match '^\.\.($|[\\/])' -or [IO.Path]::IsPathRooted($rel) -or (Test-Path -LiteralPath $Logs)) { throw 'Choose a new TEMP log directory.' }
$Core=$paths.Core; $fixture=Join-Path $paths.Layer 'native.json'; $classes=Join-Path $Logs 'classes'
New-Item -ItemType Directory -Path $classes | Out-Null
javac '-J-Dfile.encoding=UTF-8' -encoding UTF-8 --release 17 -d $classes -cp "$Core/*" `
    (Join-Path $PSScriptRoot 'VerifyAddTextSmall.java') (Join-Path $PSScriptRoot 'VerifyArroyoZgrBodies.java')
$java = Join-Path (Split-Path -Parent $Core) 'jre/bin/java.exe'
$roots = [ordered]@{stock=$Core;baseline=(Join-Path $paths.Baseline 'overlay');localized=(Join-Path $paths.Layer 'overlay')}
$traceBy=@{}; $labelsBy=@{}
Push-Location $Logs
try {
    foreach ($entry in $roots.GetEnumerator()) {
        $log = Join-Path $Logs "native-$($entry.Key).log"
        & $java '-Dfile.encoding=UTF-8' "-Djava.library.path=$Core/native/windows" --enable-preview -noverify -Xmx600m `
            -cp "$classes;$Core/*" VerifyArroyoZgrBodies $entry.Value $fixture $entry.Key *> $log
        $lines=Get-Content -LiteralPath $log -Encoding utf8
        $trace=@($lines | Where-Object {$_ -match '^(BUCKET|TRACE|CONTROL|PASS) '})
        $labels=@($lines | Where-Object {$_ -match '^LABEL '})
        if($trace.Count -ne 23 -or $labels.Count -ne 16 -or $trace[-1] -cne 'PASS 16 complete scenario traces; 1 mixed-state control; 5 complete ordered buckets') {throw "Trace coverage missing in $log"}
        $traceBy[$entry.Key]=$trace -join "`n"; $labelsBy[$entry.Key]=$labels -join "`n"
    }
} finally {Pop-Location}
if ($traceBy.stock -cne $traceBy.baseline -or $traceBy.baseline -cne $traceBy.localized) {throw 'Route mutations, keys, or visible callback sequence not identical.'}
if ($labelsBy.baseline -cne $labelsBy.localized) {throw 'Already localized option labels changed.'}
$traceBy.baseline | Set-Content -LiteralPath (Join-Path $Logs 'compare.log') -Encoding utf8
$labelsBy.baseline | Set-Content -LiteralPath (Join-Path $Logs 'preserved-labels.log') -Encoding utf8
$trace[-1]
