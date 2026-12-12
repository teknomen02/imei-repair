[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$InstallRoot
)

$ErrorActionPreference = "Stop"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$platformToolsUrl = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"
$googleUsbDriverUrl = "https://dl.google.com/android/repository/extras/google_usb_driver.zip"
$vcRuntimeUrl = "https://aka.ms/vs/17/release/vc_redist.x64.exe"
$tempRoot = Join-Path ([IO.Path]::GetTempPath()) ("old-gsm-tools-" + [guid]::NewGuid())
$platformToolsRoot = Join-Path $InstallRoot "platform-tools"

function Download-File {
    param(
        [string]$Uri,
        [string]$Destination
    )

    Invoke-WebRequest -Uri $Uri -OutFile $Destination -UseBasicParsing
    if (-not (Test-Path -LiteralPath $Destination)) {
        throw "Indirilen dosya bulunamadi: $Uri"
    }
}

try {
    New-Item -ItemType Directory -Path $tempRoot -Force | Out-Null

    $platformToolsZip = Join-Path $tempRoot "platform-tools.zip"
    Download-File -Uri $platformToolsUrl -Destination $platformToolsZip
    if (Test-Path -LiteralPath $platformToolsRoot) {
        Remove-Item -LiteralPath $platformToolsRoot -Recurse -Force
    }
    Expand-Archive -LiteralPath $platformToolsZip -DestinationPath $InstallRoot -Force

    $adb = Join-Path $platformToolsRoot "adb.exe"
    $fastboot = Join-Path $platformToolsRoot "fastboot.exe"
    if (-not (Test-Path -LiteralPath $adb) -or -not (Test-Path -LiteralPath $fastboot)) {
        throw "Platform Tools paketi adb.exe veya fastboot.exe icermiyor."
    }

    [Environment]::SetEnvironmentVariable(
        "OLD_GSM_TOOLS_HOME",
        $InstallRoot,
        [EnvironmentVariableTarget]::Machine
    )

    $vcRuntime = Join-Path $tempRoot "vc_redist.x64.exe"
    Download-File -Uri $vcRuntimeUrl -Destination $vcRuntime
    $vcProcess = Start-Process -FilePath $vcRuntime -ArgumentList "/quiet", "/norestart" -Wait -PassThru
    if ($vcProcess.ExitCode -notin @(0, 3010)) {
        throw "Visual C++ Redistributable kurulumu basarisiz: $($vcProcess.ExitCode)"
    }

    $usbDriverZip = Join-Path $tempRoot "google-usb-driver.zip"
    Download-File -Uri $googleUsbDriverUrl -Destination $usbDriverZip
    $usbDriverRoot = Join-Path $tempRoot "google-usb-driver"
    Expand-Archive -LiteralPath $usbDriverZip -DestinationPath $usbDriverRoot -Force
    $usbInf = Get-ChildItem -LiteralPath $usbDriverRoot -Filter "android_winusb.inf" -Recurse |
        Select-Object -First 1
    if ($null -eq $usbInf) {
        throw "Google USB surucu paketinde android_winusb.inf bulunamadi."
    }

    & pnputil.exe /add-driver $usbInf.FullName /install
    if ($LASTEXITCODE -ne 0) {
        throw "Google USB surucusu kurulumu basarisiz: $LASTEXITCODE"
    }

    Write-Output "OLD GSM Tools bagimliliklari kuruldu."
}
catch {
    Write-Error $_
    exit 1
}
finally {
    if (Test-Path -LiteralPath $tempRoot) {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
