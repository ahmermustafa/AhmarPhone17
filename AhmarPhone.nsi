; AhmarPhone 17 - Small Installer (NSIS)
; Build on Linux: makensis AhmarPhone.nsi
; Output: AhmarPhone17-Setup.exe - chhota installer, ~2-3 MB
; Android 17 image install ke waqt download hota hai, installer mein bundled nahi hai.
; Is liye installer chhota rehta hai.

!define APPNAME "AhmarPhone 17"
!define APPVERSION "1.1.24"
!define PUBLISHER "AhmarPhone"
!define INSTALLDIR "$PROGRAMFILES\AhmarPhone17"

Name "${APPNAME}"
OutFile "AhmarPhone17-Setup.exe"
InstallDir "${INSTALLDIR}"
InstallDirRegKey HKLM "Software\AhmarPhone17" "InstallDir"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
Icon "icon.ico"
UninstallIcon "icon.ico"

; Version info - is se file ki Properties mein Publisher / Product dikhega
; Note: Ye signing nahi hai. SmartScreen tab bhi "Unknown Publisher" kahega
; jab tak paid Code Signing Certificate se sign na ho, jo $200+/saal ka hai.
VIProductVersion "1.1.21.0"
VIAddVersionKey "ProductName" "${APPNAME}"
VIAddVersionKey "CompanyName" "${PUBLISHER}"
VIAddVersionKey "LegalCopyright" "AhmarPhone"
VIAddVersionKey "FileDescription" "AhmarPhone 17 - Lightweight Android 17 Emulator Setup"
VIAddVersionKey "FileVersion" "1.1.21.0"
VIAddVersionKey "ProductVersion" "1.1.21.0"

; Modern UI
!include "MUI2.nsh"
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$SYSDIR\wscript.exe"
!define MUI_FINISHPAGE_RUN_FUNCTION "LaunchAhmarPhone"
!define MUI_FINISHPAGE_RUN_TEXT "Open AhmarPhone 17 now"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function LaunchAhmarPhone
  ; ExecShell handles the quoted .vbs path with spaces correctly.
  ; Plain Exec cannot run a .vbs at all, which is why v10 Finish did nothing.
  ExecShell "" "$SYSDIR\wscript.exe" '"$INSTDIR\AhmarPhone17.vbs"'
FunctionEnd

Section "Install"
  SetOutPath "$INSTDIR"
  File "AhmarPhone17.vbs"
  File "Start-AhmarPhone17.bat"
  File "uninstall-cleanup.ps1"
  File "app.py"
  File "logo.png"
  File "logo-128.png"
  File "icon.ico"
  File "auto_setup.ps1"
  File "avd-config.ini"
  File "README.txt"

  WriteRegStr HKLM "Software\AhmarPhone17" "InstallDir" "$INSTDIR"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\AhmarPhone17" "DisplayName" "${APPNAME}"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\AhmarPhone17" "UninstallString" "$INSTDIR\uninstall.exe"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\AhmarPhone17" "DisplayVersion" "${APPVERSION}"
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\AhmarPhone17" "NoModify" 1
  WriteRegDWORD HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\AhmarPhone17" "NoRepair" 1

  CreateDirectory "$SMPROGRAMS\AhmarPhone 17"
  CreateShortCut "$SMPROGRAMS\AhmarPhone 17\AhmarPhone 17.lnk" "$SYSDIR\wscript.exe" '"$INSTDIR\AhmarPhone17.vbs"' "$INSTDIR\icon.ico" 0
  CreateShortCut "$DESKTOP\AhmarPhone 17.lnk" "$SYSDIR\wscript.exe" '"$INSTDIR\AhmarPhone17.vbs"' "$INSTDIR\icon.ico" 0
  CreateShortCut "$SMPROGRAMS\AhmarPhone 17\Uninstall.lnk" "$INSTDIR\uninstall.exe" "" "$INSTDIR\icon.ico" 0

  WriteUninstaller "$INSTDIR\uninstall.exe"
SectionEnd

Section "Uninstall"
  ExecWait 'powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "$INSTDIR\uninstall-cleanup.ps1"'
  Delete "$INSTDIR\uninstall.exe"
  Delete "$INSTDIR\*.*"
  RMDir "$INSTDIR"
  Delete "$DESKTOP\AhmarPhone 17.lnk"
  Delete "$SMPROGRAMS\AhmarPhone 17\*.*"
  RMDir "$SMPROGRAMS\AhmarPhone 17"
  DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\AhmarPhone17"
  DeleteRegKey HKLM "Software\AhmarPhone17"
SectionEnd
