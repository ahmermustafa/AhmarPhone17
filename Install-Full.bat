@echo off
REM AhmarPhone 17 v35 (1.1.24) - Full installer (also run by Setup.exe).
REM Double-click Setup.exe, or right-click this file and choose "Run as administrator".
title AhmarPhone 17 v35 - Full Install
REM Ask for administrator permission if not already admin (needed to write to Program Files)
net session >nul 2>&1
if %errorlevel% neq 0 (
  echo Requesting administrator permission...
  REM v34: relaunch through Install-Hidden.vbs so the elevated install
  also runs with NO CMD window. If the VBS is not next to this file
  (manual re-run from Program Files), fall back to running the .bat.
  if exist "%~dp0Install-Hidden.vbs" (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath 'wscript.exe' -ArgumentList '\"%~dp0Install-Hidden.vbs\"' -Verb RunAs"
  ) else (
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  )
  exit /b
)
echo Installing AhmarPhone 17 v35...
echo.
if not exist "C:\Program Files\AhmarPhone17" mkdir "C:\Program Files\AhmarPhone17"
echo Copying files...
REM v33: only the files the app actually uses. The dead launchers
REM (launcher.py, launcher.ps1, launcher.bat, run-gui.bat, AhmarPhone17.bat,
REM auto_setup.py) and the unread config.json are no longer shipped.
copy /Y "%~dp0app.py" "C:\Program Files\AhmarPhone17\app.py"
copy /Y "%~dp0auto_setup.ps1" "C:\Program Files\AhmarPhone17\auto_setup.ps1"
copy /Y "%~dp0AhmarPhone17.vbs" "C:\Program Files\AhmarPhone17\AhmarPhone17.vbs"
copy /Y "%~dp0Start-AhmarPhone17.bat" "C:\Program Files\AhmarPhone17\Start-AhmarPhone17.bat"
copy /Y "%~dp0uninstall-cleanup.ps1" "C:\Program Files\AhmarPhone17\uninstall-cleanup.ps1"
copy /Y "%~dp0avd-config.ini" "C:\Program Files\AhmarPhone17\avd-config.ini"
copy /Y "%~dp0logo.png" "C:\Program Files\AhmarPhone17\logo.png"
copy /Y "%~dp0logo-128.png" "C:\Program Files\AhmarPhone17\logo-128.png"
copy /Y "%~dp0icon.ico" "C:\Program Files\AhmarPhone17\icon.ico"
copy /Y "%~dp0README.txt" "C:\Program Files\AhmarPhone17\README.txt"
echo Creating shortcuts...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\AhmarPhone 17.lnk'); $s.TargetPath='C:\Windows\System32\wscript.exe'; $s.Arguments='\"C:\Program Files\AhmarPhone17\AhmarPhone17.vbs\"'; $s.IconLocation='C:\Program Files\AhmarPhone17\icon.ico'; $s.Save()"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p=[Environment]::GetFolderPath('Programs')+'\AhmarPhone 17'; if(-not (Test-Path $p)){New-Item -ItemType Directory -Path $p | Out-Null}; $s=(New-Object -ComObject WScript.Shell).CreateShortcut($p+'\AhmarPhone 17.lnk'); $s.TargetPath='C:\Windows\System32\wscript.exe'; $s.Arguments='\"C:\Program Files\AhmarPhone17\AhmarPhone17.vbs\"'; $s.IconLocation='C:\Program Files\AhmarPhone17\icon.ico'; $s.Save()"
echo.
echo Done! AhmarPhone 17 v35 is installed.
echo.
echo Opening the app - it will install everything by itself,
echo then start the mobile by itself. You do not need to click anything.
wscript.exe "C:\Program Files\AhmarPhone17\AhmarPhone17.vbs" --auto
echo The app is opening. You can close this window.
