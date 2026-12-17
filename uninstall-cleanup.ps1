# AhmarPhone 17 - Full Uninstall Cleanup (runs from Control Panel uninstall too)
# Deletes the mobiles, Android 17 image, shortcuts and registry entries.
# This is why Control Panel uninstall is now a full uninstall, not just the app folder.
# v33: knows ALL 4 mobiles (not just the old AhmarPhone_17_API37) and the
# Play Store image. Sets JAVA_HOME to the SDK's own JRE so avdmanager and
# sdkmanager work on a PC with no system Java.
$SDK = "$env:LOCALAPPDATA\Android\Sdk"
$AvdNames = @("Galaxy_S26_Ultra", "Google_Pixel_7", "Galaxy_S24_Ultra", "Galaxy_S23_Ultra", "AhmarPhone_17_API37")
$Images = @("system-images;android-37.0;google_apis_playstore_ps16k;x86_64", "system-images;android-37.0;google_apis_ps16k;x86_64")
$JreDir = "$SDK\jre"
if (Test-Path "$JreDir\bin\java.exe") {
    $env:JAVA_HOME = $JreDir
    $env:PATH = "$JreDir\bin;" + $env:PATH
}
$env:JAVA_TOOL_OPTIONS = "-Djava.net.preferIPv4Stack=true"
try { & "$SDK\platform-tools\adb.exe" -s emulator-5554 emu kill } catch {}
try { Get-Process emulator -ErrorAction SilentlyContinue | Stop-Process -Force } catch {}
try { Get-Process qemu-system-x86_64 -ErrorAction SilentlyContinue | Stop-Process -Force } catch {}
$AvdManager = "$SDK\cmdline-tools\latest\bin\avdmanager.bat"
foreach ($AvdName in $AvdNames) {
    if (Test-Path $AvdManager) { & $AvdManager delete avd -n $AvdName }
    Remove-Item "$env:USERPROFILE\.android\avd\$AvdName.avd" -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item "$env:USERPROFILE\.android\avd\$AvdName.ini" -Force -ErrorAction SilentlyContinue
}
$SdkManager = "$SDK\cmdline-tools\latest\bin\sdkmanager.bat"
if (Test-Path $SdkManager) {
    foreach ($Image in $Images) { & $SdkManager --uninstall $Image }
}
Remove-Item "$env:USERPROFILE\Desktop\AhmarPhone 17.lnk" -Force -ErrorAction SilentlyContinue
Remove-Item "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\AhmarPhone 17" -Recurse -Force -ErrorAction SilentlyContinue
