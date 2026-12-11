param([Parameter(Mandatory=$true)][string]$Output)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$tempRoot = [System.IO.Path]::GetFullPath($env:TEMP).TrimEnd('\') + '\'
$out = [System.IO.Path]::GetFullPath($Output)
if (-not $out.StartsWith($tempRoot, [StringComparison]::OrdinalIgnoreCase) -or (Test-Path -LiteralPath $out)) { throw 'Output must be a new directory under TEMP' }
New-Item -ItemType Directory -Path $out | Out-Null
Get-ChildItem -LiteralPath $PSScriptRoot -File | Copy-Item -Destination $out
Push-Location $repo
try {
    & (Join-Path $out 'run-native.ps1') -Repo $repo *> (Join-Path $out 'replay.log')
    python -X utf8 (Join-Path $out 'verify-firstpass.py') *> (Join-Path $out 'firstpass-check.log')
    python -X utf8 (Join-Path $out 'formal.py') *> (Join-Path $out 'formal.log')
} finally { Pop-Location }
