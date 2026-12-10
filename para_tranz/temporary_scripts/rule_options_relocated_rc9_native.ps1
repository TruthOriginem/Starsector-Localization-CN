param(
    [Parameter(Mandatory)] [string]$Rc8Core,
    [Parameter(Mandatory)] [string]$Rc9Core,
    [Parameter(Mandatory)] [string]$Layer
)
$ErrorActionPreference = 'Stop'
$Rc8Core = (Resolve-Path -LiteralPath $Rc8Core).Path
$Rc9Core = (Resolve-Path -LiteralPath $Rc9Core).Path
$overlay = Join-Path (Resolve-Path -LiteralPath $Layer).Path 'overlay'
$java = Join-Path (Split-Path $Rc9Core) 'jre/bin/java.exe'
$native = Join-Path $Rc9Core 'native/windows'
$fixture = Join-Path $PSScriptRoot 'rule_options_relocated_rc9_native.json'
$scratch = Join-Path ([System.IO.Path]::GetTempPath()) ('starsector-rc9-relocation-native-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $scratch | Out-Null
& javac '-J-Dfile.encoding=UTF-8' --release 17 -encoding UTF-8 -cp "$Rc9Core/*" -d $scratch "$PSScriptRoot/VerifyAddTextSmall.java" "$PSScriptRoot/VerifyLostAnchors.java"
if ($LASTEXITCODE -ne 0) { throw "编译失败：$scratch" }
Push-Location $scratch
try {
    foreach ($case in @(
        @('rc8', $Rc8Core, "$Rc8Core/*;$Rc9Core/*"),
        @('en', $Rc9Core, "$Rc9Core/*"),
        @('zh', $overlay, "$Rc9Core/*")
    )) {
        $lang, $data, $jars = $case
        $log = Join-Path $scratch "$lang.log"
        & $java '-Dfile.encoding=UTF-8' '-Djava.awt.headless=true' "-Djava.library.path=$native" --enable-preview -noverify -Xmx720m -cp "$scratch;$jars" VerifyLostAnchors $data $lang $fixture *> $log
        if ($LASTEXITCODE -ne 0) {
            Get-Content -LiteralPath $log -Encoding utf8 -Tail 18
            throw "原版规则加载或派发检查失败：$log"
        }
        "${lang}: $(Get-Content -LiteralPath $log -Encoding utf8 -Tail 1)"
    }
} finally {
    Pop-Location
}
"报告：$scratch"
