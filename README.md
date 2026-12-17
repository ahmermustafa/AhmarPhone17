# AhmarPhone 17

A free, lightweight Android 17 emulator for Windows, with Play Store. One-click installer, no command window, no ads, no cost.

AhmarPhone 17 runs a real Android 17 phone on your PC. Install any app from the Play Store, just like a real phone. No SIM needed.

- **Free forever.** No paid version, no ads, no data collection. MIT licensed.
- **Lightweight.** Small installer (under 1 MB). Android 17 downloads during install, about 2.1 GB, then everything runs offline.
- **One-click install.** The setup installs Python, Java, the Android SDK, the emulator and the phone by itself, then starts the phone by itself.
- **4 phones to choose from.** Samsung Galaxy S26 Ultra, Google Pixel 7, Samsung Galaxy S24 Ultra, Samsung Galaxy S23 Ultra. All run Android 17 with Play Store.
- **Quick Boot.** After the first boot, the phone starts in seconds.
- **Fully uninstalls from inside the app.** One click removes the phone, the Android image and the shortcuts.

## Download

Download **`AhmarPhone17-Setup-v35.zip`** from this repository (it is in the file list above), or from the [Releases page](https://github.com/ahmermustafa/AhmarPhone17/releases).

> The release zip is the only file you need. Do not download the source code unless you want to build it yourself.

## Install

1. Extract the downloaded zip. You will see `AhmarPhone17-Setup-vXX.exe` inside.
2. Double-click `AhmarPhone17-Setup-vXX.exe`.
3. Click **Yes** on "Install AhmarPhone 17 now?".
4. Click **Yes** on the Windows admin prompt (the installer needs admin rights once, to install the Windows features and the program files).
5. **Do nothing else.** The app opens and installs everything by itself: Python, Java, SDK tools, Android 17, licences, and the phone. Then it starts the phone by itself.

The first install needs internet and takes a while, mostly the Android 17 download (about 2.1 GB). First boot takes 2-3 minutes. Wait for the home screen.

> The installer is not code-signed, so Windows SmartScreen shows an "Unknown Publisher" warning. That is expected for a free, unsigned installer. Click **Run** to continue.

## System requirements

- Windows 10 or 11, 64-bit
- 8 GB RAM (the phone uses 4 GB, Windows needs the rest - close Chrome and heavy apps while the phone runs)
- 4 CPU cores recommended
- About 8 GB free disk space (Android image, phone data and tools)
- Internet for the first install only
- Virtualization (SVM / VT-x) turned ON in BIOS, and Windows Hypervisor Platform turned on (the installer turns the Windows feature on for you; BIOS can only be changed by you)

## How to use

- **Choose Mobile:** pick S26 Ultra, Pixel 7, S24 Ultra or S23 Ultra from the dropdown. The phone is created when you install, and remembered next time.
- **Start Mobile:** starts the phone. If it is already running, it brings the phone window to the front.
- **Graphics:** Auto picks the best graphics (your graphics card). If you ever get a black screen, switch to SwiftShader.
- **Wipe Data & Cold Boot:** factory-resets the phone and cold-boots it. Use it if the phone is stuck on the Google logo for more than 10 minutes. Your apps and data inside the phone are deleted. Android 17 is NOT downloaded again.
- **Save Boot Log:** saves the phone's boot log to `Downloads\boot-log.txt`. Send that file if you report a boot problem.
- **Fully Uninstall:** deletes the phone, all its apps and data, the Android 17 image, and the shortcuts.

**Play Store:** the first time you open the Play Store, sign in with your own Google account. The installer never asks for your Google password.

## Building from source

You do not need to build anything to use AhmarPhone 17. Use the release zip above.

If you want to build the installer yourself:

1. Clone this repository.
2. The installer is built from the files in this folder. `Install-Full.bat` (run as administrator) copies everything to `C:\Program Files\AhmarPhone17`, creates the Desktop and Start Menu shortcuts, and opens the app.
3. `AhmarPhone.nsi` is the NSIS installer script (needs NSIS installed).
4. The app itself is `app.py` (Python + Tkinter). It needs Python 3.12+ to run directly. `AhmarPhone17.vbs` finds Python and opens the app.

Note: `logo.png`, `logo-128.png` and `icon.ico` are not in this repository (GitHub file uploads here are text-only). They ship inside the release zip. The app runs fine without them, it just shows no logo.

## What it is, honestly

- The Android system is Google's official Android 17 system image (API 37, with Google Play Store). It is not Samsung's One UI firmware, Samsung does not release One UI as an emulator image.
- The phone name (for example "Galaxy S26 Ultra") is the device profile: screen size, resolution and density. Settings > About phone shows Google's test device model, because that text comes from Google's system image.
- The emulator core is Google's official Android Emulator (QEMU + WHPX). This project is the branded launcher, installer and configuration around it, not a from-scratch emulator.

## Uninstall

Open the app and click **Fully Uninstall - Delete Everything**. Or use Windows Settings > Apps > AhmarPhone 17 > Uninstall. Both remove the phone, the Android image and the shortcuts.

## License

MIT License. Free to use, copy, change and share. See [LICENSE](LICENSE).
