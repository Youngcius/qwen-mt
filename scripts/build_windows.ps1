param(
    [string]$Version = "0.1.0",
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"

$RunningOnWindows = $env:OS -eq "Windows_NT"
if ($PSVersionTable.PSEdition -eq "Core") {
    $RunningOnWindows = $IsWindows
}

if (-not $RunningOnWindows) {
    Write-Error "This script must be run on Windows."
    exit 1
}

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $ProjectRoot

function Invoke-Checked {
    param(
        [Parameter(Mandatory = $true)]
        [scriptblock]$Command
    )

    & $Command
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}

$BuildVenv = Join-Path $ProjectRoot ".venv-build"
$BuildPython = Join-Path $BuildVenv "Scripts\python.exe"

if (-not (Test-Path $BuildPython)) {
    Invoke-Checked { python -m venv $BuildVenv }
}

if ($env:QWENTRANS_UPGRADE_PIP -eq "1") {
    Invoke-Checked { & $BuildPython -m pip install --upgrade pip }
}
Invoke-Checked { & $BuildPython -m pip install -r requirements.txt }
Invoke-Checked { & $BuildPython -m pip install -r requirements-build.txt }
$HadQwenTransVersion = Test-Path Env:\QWENTRANS_VERSION
$PreviousQwenTransVersion = $env:QWENTRANS_VERSION
$env:QWENTRANS_VERSION = $Version
try {
    Invoke-Checked { & $BuildPython -m PyInstaller --noconfirm --clean QwenTrans.windows.spec }
}
finally {
    if ($HadQwenTransVersion) {
        $env:QWENTRANS_VERSION = $PreviousQwenTransVersion
    }
    else {
        Remove-Item Env:\QWENTRANS_VERSION -ErrorAction SilentlyContinue
    }
}

New-Item -ItemType Directory -Force -Path "release" | Out-Null

if ($SkipInstaller) {
    Write-Host "Built Windows app directory: dist\QwenTrans"
    exit 0
}

$IsccCommand = Get-Command iscc -ErrorAction SilentlyContinue
$IsccPath = if ($null -ne $IsccCommand) { $IsccCommand.Source } else { $null }

if ($null -eq $IsccPath) {
    $CommonIsccPaths = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
        "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        "C:\Program Files\Inno Setup 6\ISCC.exe"
    )
    foreach ($Path in $CommonIsccPaths) {
        if (Test-Path $Path) {
            $IsccPath = $Path
            break
        }
    }
}

if ($null -eq $IsccPath) {
    Write-Warning "Inno Setup compiler (iscc) was not found. Install Inno Setup, then rerun this script to create the installer."
    Write-Host "Built Windows app directory: dist\QwenTrans"
    exit 0
}

Invoke-Checked { & $IsccPath "/DMyAppVersion=$Version" "packaging\windows\QwenTrans.iss" }
Write-Host "Built Windows app directory: dist\QwenTrans"
Write-Host "Built Windows installer: release\QwenTrans-Setup-$Version-Windows.exe"
