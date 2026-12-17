# AhmarPhone 17 - Auto Setup (PowerShell, no Python required)
# v33: this script does ONE job now - install Python if it is missing,
# check virtualization, and turn on Windows Hypervisor Platform.
# Everything else (SDK tools, Java, Android 17, the mobile) is done by
# the app itself (app.py). The old version of this file duplicated the
# whole setup and created the old AhmarPhone_17_API37 phone.
param([switch]$Silent)
# FAST downloads: PowerShell progress bar makes Invoke-WebRequest 10x slower.
# Turn it off, and prefer native curl.exe (Windows 10/11 built-in) over Invoke-WebRequest.
$ProgressPreference = "SilentlyContinue"
# In Silent / hidden mode there is no one to press Enter, so Read-Host is skipped.
function Pause-IfNeeded { if (-not $Silent) { Read-Host "Press Enter to close" } }
# Just double-click it, everything happens automatically.
# Admin rights are required, Windows will ask for them.

$ErrorActionPreference = "Stop"
$SDK = "$env:LOCALAPPDATA\Android\Sdk"

Write-Host "=== AhmarPhone 17 - Auto Setup ===" -ForegroundColor Cyan

# 1. Admin check
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "Restarting as administrator..." -ForegroundColor Yellow
    Start-Process powershell -ArgumentList "-ExecutionPolicy Bypass -File `"$PSCommandPath`"" -Verb RunAs
    exit
}

# 2a. Python check / install - the GUI app needs Python, so install it if it is missing
# Python 3.12.10, 64-bit, official python.org installer, 26 MB, free, silent per-user install
$pyCmd = Get-Command python -ErrorAction SilentlyContinue
$pywCmd = Get-Command pythonw -ErrorAction SilentlyContinue
$defaultPy = "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
if ($pyCmd -or $pywCmd -or (Test-Path $defaultPy)) {
    Write-Host "Python is already installed."
} else {
    Write-Host "Python was not found. Downloading Python 3.12.10 (26 MB)..." -ForegroundColor Green
    $pyUrl = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
    $pyInstaller = "$env:TEMP\python-3.12.10-amd64.exe"
    if (Get-Command curl.exe -ErrorAction SilentlyContinue) { curl.exe -4 --http1.1 -L --fail --retry 3 -o $pyInstaller $pyUrl } else { Invoke-WebRequest -Uri $pyUrl -OutFile $pyInstaller -UseBasicParsing }
    Write-Host "Installing Python (silent, no admin prompt, adds Python to PATH)..." -ForegroundColor Green
    Start-Process -FilePath $pyInstaller -ArgumentList "/quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_tcltk=1 Include_test=0" -Wait
    Remove-Item $pyInstaller -Force -ErrorAction SilentlyContinue
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path","User") + ";" + [System.Environment]::GetEnvironmentVariable("Path","Machine")
    if (Test-Path $defaultPy) {
        Write-Host "Python is installed."
    } else {
        Write-Host "Python install finished. If the app does not open, restart the PC once and run Setup again."
    }
}

# 2. BIOS Virtualization check - FAST check
# Get-ComputerInfo is NOT used, it gets stuck on "Loading processor information" and takes minutes.
# Get-CimInstance Win32_Processor answers in 2 seconds.
# v33: also check HypervisorPresent - once Hyper-V / WHPX is running,
# VirtualizationFirmwareEnabled often reports False even though it works.
try {
    $virt = (Get-CimInstance Win32_Processor).VirtualizationFirmwareEnabled
    $hyper = (Get-CimInstance Win32_ComputerSystem).HypervisorPresent
    Write-Host "BIOS Virtualization: $virt, Hypervisor running: $hyper"
    if (($virt -eq $false) -and ($hyper -ne $true)) {
        Write-Host "!!! Virtualization is OFF in BIOS." -ForegroundColor Red
        Write-Host "This step cannot be automated. Restart your PC, go to BIOS, turn on SVM / VT-x, then run Setup again."
        Pause-IfNeeded
        exit 1
    }
} catch {
    Write-Host "Virtualization could not be checked, continuing..."
}

# 3. Turn on Windows features
# v33: the old name Microsoft-Hyper-V-Hypervisor does not exist on
# Windows Home. The emulator needs HypervisorPlatform.
Write-Host "Turning on Windows Hypervisor Platform..." -ForegroundColor Green
Enable-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform -All -NoRestart | Out-Null
Enable-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform -All -NoRestart | Out-Null
$state = (Get-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform).State
if ($state -eq "Enabled") {
    Write-Host "Windows Hypervisor Platform is turned on."
} else {
    Write-Host "Windows Hypervisor Platform could NOT be turned on. Run this script as administrator." -ForegroundColor Red
}

Write-Host ""
Write-Host "Done! Python is ready. Now open the AhmarPhone 17 app - it will install everything else by itself." -ForegroundColor Green
Pause-IfNeeded
