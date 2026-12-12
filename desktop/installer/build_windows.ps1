[CmdletBinding()]
param(
    [string]$InnoSetupCompiler = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
)

$ErrorActionPreference = "Stop"
$desktopRoot = Split-Path -Parent $PSScriptRoot
Set-Location $desktopRoot

python -m pip install --upgrade -r requirements-build.txt
python .\tools\generate_icon.py
python -m PyInstaller --clean --noconfirm old_gsm_tools.spec

if (-not (Test-Path -LiteralPath $InnoSetupCompiler)) {
    throw "Inno Setup bulunamadi: $InnoSetupCompiler"
}

& $InnoSetupCompiler (Join-Path $PSScriptRoot "OLDGSMTools.iss")
if ($LASTEXITCODE -ne 0) {
    throw "Setup.exe olusturulamadi. ISCC cikis kodu: $LASTEXITCODE"
}

Write-Output "Kurulum paketi: $desktopRoot\dist-installer\OLD-GSM-Tools-Setup.exe"
