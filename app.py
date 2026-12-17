"""
AhmarPhone 17 - GUI App (No CMD window)
This is the real software. Run it with pythonw.exe, no black CMD window will open.

pythonw app.py

Features:
- Setup runs inside the GUI, with an overall progress bar AND a separate progress bar for every step
- Every step shows Waiting / Running... / Done with its own % and MB downloaded
- Download Details box shows Speed (MB/s), Downloaded, Remaining, Time Left (ETA) and Total - everything, live
- Download speed is measured in real time, remaining = total - downloaded, ETA = remaining / speed
- Get-ComputerInfo is NOT used (it is slow and gets stuck on "Loading processor information")
  Fast WMI check is used instead: Get-CimInstance Win32_Processor
- All PowerShell / emulator commands run with CREATE_NO_WINDOW
- Fully Uninstall button is inside the app: it deletes the AVD, Android 17 image, shortcuts, registry entries and the app folder
- All user-visible text is in English
- Logo is shown at the top and used as the window icon
- Responsive layout: window size adapts to every laptop / PC screen, with a scrollbar so nothing goes off-screen
"""
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import subprocess
import threading
import os
import re
import sys
import shutil
import time
import urllib.request
from pathlib import Path

# Every setup step has its own progress bar
STEPS = [
    ("0. Install Python (26 MB)", "Installs Python 3.12 if it is missing"),
    ("1. Check Virtualization", "Checks if BIOS virtualization is ON"),
    ("2. Windows Features", "Turns on Hypervisor Platform"),
    ("3. Download SDK Tools + Java", "Downloads Java 17 (43 MB) + SDK Tools (150 MB)"),
    ("4. Accept Licenses", "Accepts Android SDK licenses"),
    ("5. Download Android 17 (2.1 GB)", "Downloads Android 17 Play Store image"),
    ("6. Create Mobile (AVD)", "Creates Galaxy S26 Ultra mobile"),
]

BASE = Path(__file__).parent
SDK = Path(os.path.expanduser("~")) / "AppData" / "Local" / "Android" / "Sdk"
# v33: the Play Store image. google_apis_ps16k has NO Play Store -
# it is Google APIs only. The Play Store image is google_apis_playstore_ps16k.
IMAGE = "system-images;android-37.0;google_apis_playstore_ps16k;x86_64"
OLD_IMAGE = "system-images;android-37.0;google_apis_ps16k;x86_64"
AVD_NAME = "Galaxy_S26_Ultra"
VERSION = "1.1.24"  # v35: ONE version number, shown in the window title
# v29: 4 mobiles to choose from in the app. All run Android 17 with
# Play Store, 4 GB RAM, 20 GB data. Only the screen, name and size differ.
DEVICES = {
    "s26_ultra": {"label": "Samsung Galaxy S26 Ultra", "avd": "Galaxy_S26_Ultra", "maker": "Samsung", "hw": "galaxy_s26_ultra", "w": 1440, "h": 3120, "dpi": 560, "inch": "6.9"},
    "pixel_7": {"label": "Google Pixel 7", "avd": "Google_Pixel_7", "maker": "Google", "hw": "pixel_7", "w": 1080, "h": 2400, "dpi": 420, "inch": "6.3"},
    "s24_ultra": {"label": "Samsung Galaxy S24 Ultra", "avd": "Galaxy_S24_Ultra", "maker": "Samsung", "hw": "galaxy_s24_ultra", "w": 1440, "h": 3120, "dpi": 560, "inch": "6.8"},
    "s23_ultra": {"label": "Samsung Galaxy S23 Ultra", "avd": "Galaxy_S23_Ultra", "maker": "Samsung", "hw": "galaxy_s23_ultra", "w": 1440, "h": 3088, "dpi": 560, "inch": "6.8"},
}
DEVICE_ORDER = ["s26_ultra", "pixel_7", "s24_ultra", "s23_ultra"]
# v31: graphics mode. The log proves the PC has a real AMD Radeon 610M
# GPU, so ANGLE (which uses it) is the default. SwiftShader renders
# everything on the CPU and is the likely reason the G logo froze.
GPU_CHOICES = {
    "auto": "Auto - picks the best graphics (AMD GPU)",
    "angle": "ANGLE - fast, uses your graphics card",
    "host": "Host GPU - direct",
    "swiftshader_indirect": "SwiftShader - safe, slow (CPU only)",
}
GPU_ORDER = ["auto", "angle", "host", "swiftshader_indirect"]
JAVA_URL = "https://api.adoptium.net/v3/binary/latest/17/ga/windows/x64/jre/hotspot/normal/eclipse"
JRE_DIR = Path(os.path.expanduser("~")) / "AppData" / "Local" / "Android" / "Sdk" / "jre"

def run_hidden(cmd, shell=False, env=None):
    """Run a command on Windows without showing a CMD window.
    env is passed through to subprocess (v33: sdkmanager/avdmanager
    need JAVA_HOME from java_env() on a PC with no system Java)."""
    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    if env is not None:
        kwargs["env"] = env
    return subprocess.run(cmd, capture_output=True, text=True, shell=shell, **kwargs)

def run_powershell_hidden(script):
    cmd = ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", script]
    return run_hidden(cmd)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"AhmarPhone 17 v{VERSION} - Android 17 Emulator")
        # Responsive: fit every laptop / PC screen, nothing goes off-screen
        # Window is resizable, and its size is based on the actual screen size
        try:
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
        except Exception:
            sw, sh = 1366, 768
        win_w = min(620, max(480, sw - 20))
        # Leave 120px for the Windows taskbar + top bar, cap at 880px
        # so the whole window fits on a 1920x1080 screen with nothing cut off
        win_h = min(880, max(600, sh - 120))
        x = max(0, (sw - win_w) // 2)
        y = max(0, (sh - win_h) // 2)
        self.geometry(f"{win_w}x{win_h}+{x}+{y}")
        self.minsize(480, 600)
        self.resizable(True, True)
        self.setup_done = False
        self.setup_running = False
        self.wipe_next = False  # v30: next start wipes the mobile data first
        self.step_bars = {}
        self.step_labels = {}
        self.step_status = {}
        self.build_ui()

    def build_ui(self):
        # Scrollable container - on small laptop screens the user can scroll,
        # nothing is cut off or goes outside the window
        self.canvas = tk.Canvas(self, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.container = tk.Frame(self.canvas)
        self.container.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self._canvas_window = self.canvas.create_window((0, 0), window=self.container, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")
        def _on_mousewheel(event):
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        self.canvas.bind_all("<MouseWheel>", _on_mousewheel)
        # Keep container width tied to canvas width
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(self._canvas_window, width=e.width))
        # Logo - show it at the top and use it as the window icon
        try:
            logo_path = BASE / "logo-128.png"
            if logo_path.exists():
                self.logo_img = tk.PhotoImage(file=str(logo_path))
                tk.Label(self.container, image=self.logo_img).pack(pady=4)
                # Window icon
                try:
                    self.iconphoto(True, self.logo_img)
                except Exception:
                    pass
        except Exception:
            pass
        tk.Label(self.container, text="AhmarPhone 17", font=("Segoe UI", 20, "bold")).pack(pady=2)
        # v29: choose the mobile - S26 Ultra, Pixel 7, S24 Ultra, S23 Ultra
        self.device_key = self.load_device_choice()
        choose_frame = tk.Frame(self.container)
        choose_frame.pack(pady=2)
        tk.Label(choose_frame, text="Choose Mobile:", font=("Segoe UI", 10, "bold")).pack(side="left", padx=4)
        self.device_combo = ttk.Combobox(choose_frame, values=[DEVICES[k]["label"] for k in DEVICE_ORDER], state="readonly", font=("Segoe UI", 10), width=28)
        self.device_combo.set(self.current_device()["label"])
        self.device_combo.pack(side="left", padx=4)
        self.device_combo.bind("<<ComboboxSelected>>", self.on_device_change)
        # v31: graphics mode dropdown - ANGLE uses the real AMD GPU,
        # SwiftShader renders on the CPU only (slow, froze the G logo).
        self.gpu_mode = self.load_gpu_choice()
        gpu_frame = tk.Frame(self.container)
        gpu_frame.pack(pady=2)
        tk.Label(gpu_frame, text="Graphics:", font=("Segoe UI", 10, "bold")).pack(side="left", padx=4)
        self.gpu_combo = ttk.Combobox(gpu_frame, values=[GPU_CHOICES[k] for k in GPU_ORDER], state="readonly", font=("Segoe UI", 10), width=34)
        self.gpu_combo.set(GPU_CHOICES[self.gpu_mode])
        self.gpu_combo.pack(side="left", padx=4)
        self.gpu_combo.bind("<<ComboboxSelected>>", self.on_gpu_change)
        self.device_title_label = tk.Label(self.container, text="", font=("Segoe UI", 10))
        self.device_title_label.pack()
        self.device_specs_label = tk.Label(self.container, text="", font=("Segoe UI", 10))
        self.device_specs_label.pack(pady=2)
        self.update_device_labels()

        self.status = tk.Label(self.container, text="Ready", font=("Segoe UI", 11), fg="green")
        self.status.pack(pady=4)

        tk.Label(self.container, text="Overall Progress", font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=20)
        self.progress = ttk.Progressbar(self.container, length=480, mode="determinate")
        self.progress.pack(pady=4, padx=20, fill="x")
        self.overall_label = tk.Label(self.container, text="0%", font=("Segoe UI", 9))
        self.overall_label.pack()

        # Download details - speed, downloaded, remaining, ETA, everything
        dl_frame = tk.Frame(self.container, relief="groove", borderwidth=1)
        dl_frame.pack(padx=20, pady=6, fill="x")
        tk.Label(dl_frame, text="Download Details", font=("Segoe UI", 9, "bold")).grid(row=0, column=0, columnspan=4, sticky="w", padx=8, pady=2)
        self.dl_speed_label = tk.Label(dl_frame, text="Speed: -- MB/s", font=("Segoe UI", 9), width=18, anchor="w")
        self.dl_speed_label.grid(row=1, column=0, sticky="w", padx=8)
        self.dl_done_label = tk.Label(dl_frame, text="Downloaded: 0 MB", font=("Segoe UI", 9), width=20, anchor="w")
        self.dl_done_label.grid(row=1, column=1, sticky="w", padx=8)
        self.dl_left_label = tk.Label(dl_frame, text="Remaining: -- MB", font=("Segoe UI", 9), width=20, anchor="w")
        self.dl_left_label.grid(row=1, column=2, sticky="w", padx=8)
        self.dl_eta_label = tk.Label(dl_frame, text="Time Left: --", font=("Segoe UI", 9), width=16, anchor="w")
        self.dl_eta_label.grid(row=1, column=3, sticky="w", padx=8)
        self.dl_total_label = tk.Label(dl_frame, text="Total: --  •  File: --", font=("Segoe UI", 8), fg="gray", anchor="w")
        self.dl_total_label.grid(row=2, column=0, columnspan=4, sticky="w", padx=8, pady=2)

        # Per-step progress bars - every step is visible
        tk.Label(self.container, text="Setup Steps - every step has its own progress bar:", font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=20, pady=(6, 2))
        steps_frame = tk.Frame(self.container)
        steps_frame.pack(padx=20, fill="x")
        for i, (title, desc) in enumerate(STEPS):
            row = tk.Frame(steps_frame)
            row.pack(fill="x", pady=2)
            tk.Label(row, text=title, font=("Segoe UI", 9), width=32, anchor="w").grid(row=0, column=0, sticky="w")
            bar = ttk.Progressbar(row, length=140, mode="determinate")
            bar.grid(row=0, column=1, padx=6)
            status = tk.Label(row, text="Waiting", font=("Segoe UI", 9), fg="gray", width=12, anchor="w")
            status.grid(row=0, column=2, sticky="w")
            self.step_bars[i] = bar
            self.step_status[i] = status
            self.step_labels[i] = tk.Label(steps_frame, text=desc, font=("Segoe UI", 8), fg="gray", anchor="w")
            # keep desc in log only, not as extra row to save space

        btn_frame = tk.Frame(self.container)
        btn_frame.pack(pady=6)
        tk.Button(btn_frame, text="Install / Setup", command=self.start_setup_thread, bg="#1a73e8", fg="white", font=("Segoe UI", 11, "bold"), width=18, height=1).grid(row=0, column=0, padx=6)
        tk.Button(btn_frame, text="Start Mobile", command=self.start_mobile, bg="#188038", fg="white", font=("Segoe UI", 11, "bold"), width=18, height=1).grid(row=0, column=1, padx=6)
        # v30: Wipe Data & Cold Boot - for a mobile stuck on the G logo.
        tk.Button(btn_frame, text="Wipe Data & Cold Boot", command=self.wipe_and_cold_boot, bg="#e8710a", fg="white", font=("Segoe UI", 11, "bold"), width=20, height=1).grid(row=0, column=2, padx=6)
        # v32: Save Boot Log - saves the mobile's own boot log (logcat)
        # to Downloads\boot-log.txt so the real crash can be seen.
        tk.Button(btn_frame, text="Save Boot Log", command=self.save_boot_log, bg="#5f6368", fg="white", font=("Segoe UI", 11, "bold"), width=14, height=1).grid(row=0, column=3, padx=6)

        # Fully Uninstall - inside the app
        uninstall_frame = tk.Frame(self.container)
        uninstall_frame.pack(pady=2)
        tk.Button(uninstall_frame, text="Fully Uninstall - Delete Everything", command=self.ask_uninstall, bg="#c5221f", fg="white", font=("Segoe UI", 10, "bold"), width=38, height=1).pack()
        tk.Label(uninstall_frame, text="The mobile, all its apps/data, Android 17 image and shortcuts will be deleted.", font=("Segoe UI", 8), fg="gray").pack()

        tk.Label(self.container, text="Setup Log - everything runs inside this window, no CMD will open:", font=("Segoe UI", 9)).pack(anchor="w", padx=20)
        self.log = scrolledtext.ScrolledText(self.container, height=7, width=62, font=("Consolas", 9))
        self.log.pack(padx=20, pady=6)
        self.log.insert("end", "AhmarPhone 17 is ready.\nClick Install and the setup will run inside this window.\n")
        # v20 ONE-CLICK: Setup.exe launches the app with --auto, so the
        # install starts by itself and the mobile starts by itself when
        # done. The user clicks nothing after Setup.exe.
        self.auto_mode = "--auto" in sys.argv
        if self.auto_mode:
            self.log.insert("end", "Auto install started by Setup.exe - installing everything now.\n")
            self.after(1500, self.start_setup_thread)

    def _on_ui_thread(self, fn):
        """v33: Tkinter is not thread-safe. UI updates from a worker
        thread must go through self.after(0, ...) or the app can freeze
        or crash at random. Call this with the update to run."""
        if threading.current_thread() is threading.main_thread():
            fn()
        else:
            self.after(0, fn)

    def log_msg(self, msg):
        def _do():
            self.log.insert("end", msg + "\n")
            self.log.see("end")
            self.update_idletasks()
        self._on_ui_thread(_do)

    def set_status(self, msg, color="black"):
        def _do():
            self.status.config(text=msg, fg=color)
            self.update_idletasks()
        self._on_ui_thread(_do)

    def set_progress(self, val):
        def _do():
            self.progress["value"] = val
            self.overall_label.config(text=f"{int(val)}%")
            self.update_idletasks()
        self._on_ui_thread(_do)

    @staticmethod
    def format_eta(seconds):
        if seconds is None or seconds <= 0 or seconds > 86400:
            return "--"
        seconds = int(seconds)
        if seconds < 60:
            return f"{seconds}s left"
        mins, secs = divmod(seconds, 60)
        if mins < 60:
            return f"{mins}m {secs}s left"
        hrs, mins = divmod(mins, 60)
        return f"{hrs}h {mins}m left"

    def update_download_info(self, downloaded_mb, total_mb, speed_mbps, filename=""):
        """Show speed, downloaded, remaining, ETA and total - everything."""
        self._update_download_info_ui(downloaded_mb, total_mb, speed_mbps, filename)

    def _update_download_info_ui(self, downloaded_mb, total_mb, speed_mbps, filename=""):
        if threading.current_thread() is not threading.main_thread():
            self.after(0, lambda: self._update_download_info_ui(downloaded_mb, total_mb, speed_mbps, filename))
            return
        remaining_mb = max(0, total_mb - downloaded_mb)
        eta = (remaining_mb / speed_mbps) if speed_mbps and speed_mbps > 0 else None
        self.dl_speed_label.config(text=f"Speed: {speed_mbps:.2f} MB/s" if speed_mbps else "Speed: -- MB/s")
        self.dl_done_label.config(text=f"Downloaded: {downloaded_mb:.1f} MB")
        self.dl_left_label.config(text=f"Remaining: {remaining_mb:.1f} MB")
        self.dl_eta_label.config(text=f"Time Left: {self.format_eta(eta)}")
        total_text = f"Total: {total_mb:.1f} MB"
        if filename:
            total_text += f"  •  File: {filename}"
        self.dl_total_label.config(text=total_text)
        self.update_idletasks()

    def reset_download_info(self):
        self.dl_speed_label.config(text="Speed: -- MB/s")
        self.dl_done_label.config(text="Downloaded: 0 MB")
        self.dl_left_label.config(text="Remaining: -- MB")
        self.dl_eta_label.config(text="Time Left: --")
        self.dl_total_label.config(text="Total: --  •  File: --")
        self.update_idletasks()

    def set_step(self, idx, percent, status_text, color="black"):
        """Update one step's own progress bar and status."""
        def _do():
            if idx in self.step_bars:
                self.step_bars[idx]["value"] = percent
            if idx in self.step_status:
                self.step_status[idx].config(text=status_text, fg=color)
            self.update_idletasks()
        self._on_ui_thread(_do)

    def step_start(self, idx):
        self.set_step(idx, 5, "Running...", "blue")

    def step_done(self, idx):
        self.set_step(idx, 100, "Done", "green")

    def step_fail(self, idx, msg="Failed"):
        self.set_step(idx, 100, msg, "red")

    def reset_steps(self):
        for i in range(len(STEPS)):
            self.set_step(i, 0, "Waiting", "gray")
        self.set_progress(0)

    def bring_emulator_front(self):
        """Force the mobile window to the front and into view.
        The window belongs to qemu-system-x86_64, not emulator.exe
        (emulator.exe is only a launcher), so look at both, and move
        the window to the middle of the screen as well."""
        ps = (
            "Add-Type -TypeDefinition 'using System; using System.Runtime.InteropServices; "
            "public class Win { [DllImport(\"user32.dll\")] public static extern bool SetForegroundWindow(IntPtr hWnd); "
            "[DllImport(\"user32.dll\")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow); "
            "[DllImport(\"user32.dll\")] public static extern bool MoveWindow(IntPtr hWnd, int x, int y, int w, int h, bool r); }'; "
            "foreach ($name in @('qemu-system-x86_64','emulator')) { "
            "$p = Get-Process $name -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1; "
            "if ($p) { [Win]::ShowWindow($p.MainWindowHandle, 9); "
            "[Win]::MoveWindow($p.MainWindowHandle, 720, 0, 480, 1040, $true); "
            "[Win]::SetForegroundWindow($p.MainWindowHandle); break } }"
        )
        run_powershell_hidden(ps)

    def current_device(self):
        return DEVICES.get(getattr(self, "device_key", "s26_ultra"), DEVICES["s26_ultra"])

    def current_avd(self):
        return self.current_device()["avd"]

    def device_choice_file(self):
        return Path(os.path.expanduser("~")) / "AppData" / "Local" / "AhmarPhone17" / "selected_device.txt"

    def load_device_choice(self):
        try:
            key = self.device_choice_file().read_text(encoding="utf-8").strip()
            return key if key in DEVICES else "s26_ultra"
        except OSError:
            return "s26_ultra"

    def save_device_choice(self):
        try:
            f = self.device_choice_file()
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(self.device_key, encoding="utf-8")
        except OSError:
            pass

    def on_device_change(self, event=None):
        label = self.device_combo.get()
        for key in DEVICE_ORDER:
            if DEVICES[key]["label"] == label:
                self.device_key = key
                break
        self.save_device_choice()
        self.update_device_labels()
        self.log_msg(f"Mobile selected: {self.current_device()['label']}")

    def update_device_labels(self):
        d = self.current_device()
        self.device_title_label.config(text=f"{d['label']}  •  Android 17  •  API 37")
        self.device_specs_label.config(text=f"{d['inch']} inch  •  {d['w']}x{d['h']}  •  4 GB RAM  •  Play Store")

    def gpu_choice_file(self):
        return Path(os.path.expanduser("~")) / "AppData" / "Local" / "AhmarPhone17" / "selected_gpu.txt"

    def load_gpu_choice(self):
        try:
            key = self.gpu_choice_file().read_text(encoding="utf-8").strip()
            return key if key in GPU_CHOICES else "auto"
        except OSError:
            return "auto"

    def save_gpu_choice(self):
        try:
            f = self.gpu_choice_file()
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(self.gpu_mode, encoding="utf-8")
        except OSError:
            pass

    def on_gpu_change(self, event=None):
        label = self.gpu_combo.get()
        for key in GPU_ORDER:
            if GPU_CHOICES[key] == label:
                self.gpu_mode = key
                break
        self.save_gpu_choice()
        self.log_msg(f"Graphics set to: {GPU_CHOICES[self.gpu_mode]}")

    def device_config_text(self):
        """The mobile config for the selected device, built from the
        S26 Ultra template by replacing only the device-specific lines."""
        d = self.current_device()
        text = (BASE / "avd-config.ini").read_text(encoding="utf-8")
        # v35: the template's image.sysdir.1 was NEVER updated in v33 -
        # it still said google_apis_ps16k, so every mobile Step 6 made
        # pointed at the old, deleted image and the emulator died with
        # "Broken AVD system path". Force the image path and tag from the
        # IMAGE constant, so the template can never drift again.
        img_path = IMAGE.replace(";", "/") + "/"
        img_tag = IMAGE.split(";")[2]
        subs = [
            (r"^image\.sysdir\.1=.*$", f"image.sysdir.1={img_path}"),
            (r"^tag\.id=.*$", f"tag.id={img_tag}"),
            (r"^AvdId=.*$", f"AvdId={d['avd']}"),
            (r"^avd\.ini\.displayname=.*$", f"avd.ini.displayname={d['label']}"),
            (r"^hw\.device\.manufacturer=.*$", f"hw.device.manufacturer={d['maker']}"),
            (r"^hw\.device\.name=.*$", f"hw.device.name={d['hw']}"),
            (r"^hw\.lcd\.density=.*$", f"hw.lcd.density={d['dpi']}"),
            (r"^hw\.lcd\.height=.*$", f"hw.lcd.height={d['h']}"),
            (r"^hw\.lcd\.width=.*$", f"hw.lcd.width={d['w']}"),
            (r"^skin\.name=.*$", f"skin.name={d['w']}x{d['h']}"),
            (r"^hw\.gpu\.mode=.*$", f"hw.gpu.mode={getattr(self, 'gpu_mode', 'auto')}"),
        ]
        for pat, rep in subs:
            text = re.sub(pat, rep, text, flags=re.MULTILINE)
        return text

    def folder_size_mb(self, folder):
        """Total size of all files under folder, in MB. Used to measure
        how much sdkmanager has actually downloaded, wherever it writes."""
        total = 0
        try:
            for root, _dirs, files in os.walk(folder):
                for f in files:
                    try:
                        total += os.path.getsize(os.path.join(root, f))
                    except OSError:
                        pass
        except OSError:
            pass
        return total // 1024 // 1024

    def start_setup_thread(self):
        if self.setup_running:
            messagebox.showwarning("Setup Already Running", "Setup is already running. Please wait, do not click Install again.")
            return
        self.setup_running = True
        threading.Thread(target=self.do_setup, daemon=True).start()

    def download_with_progress(self, url, dest, step_idx, overall_start, overall_end, mark_done=True):
        """Download a file with real %, MB, speed, remaining and ETA.
        v15 FIX for speed dropping to 0.05 MB/s and never recovering:
        1. Speed shown is now the OVERALL AVERAGE (downloaded / total time),
           not the instant speed in one 0.5s poll. The old instant speed
           crashed to 0.05 whenever curl paused for half a second to write
           to disk, and stayed low. Average speed is stable and true.
        2. Large files are now downloaded in 4 PARALLEL chunks with HTTP
           Range requests. Google throttles one connection to ~0.4 MB/s,
           4 connections together get 4x that. Parts are merged at the end.
           Range requests were verified: dl.google.com returns 206 Partial
           Content with Accept-Ranges: bytes.
        3. If a chunk fails, that chunk alone is retried, then the whole
           download falls back to single curl, then to urllib."""
        start_time = time.time()
        filename = Path(dest).name
        dest_path = Path(dest)
        # v16 FIX for WinError 32: a leftover curl.exe from a previous
        # failed / double-clicked run still holds cmdtools.zip open.
        # Kill leftover curl processes, then retry the delete.
        if dest_path.exists():
            # Retry delete: a leftover curl.exe may still hold the file.
            # Kill it, wait, and try up to 5 times before giving up.
            deleted = False
            for _try in range(5):
                try:
                    dest_path.unlink()
                    deleted = True
                    break
                except PermissionError:
                    self.log_msg("Download file is locked by an old download, stopping it...")
                    if sys.platform == "win32":
                        run_hidden(["taskkill", "/F", "/IM", "curl.exe"])
                    time.sleep(2)
            if not deleted:
                raise RuntimeError(
                    "Download file is locked by another process. "
                    "Close the AhmarPhone 17 app completely, delete "
                    f"{dest_path} manually, then open the app and click Install again."
                )
        total_bytes = 0
        total_mb = 0
        try:
            req = urllib.request.Request(url, method="HEAD")
            with urllib.request.urlopen(req, timeout=15) as resp:
                total_bytes = int(resp.headers.get("Content-Length", 0))
                total_mb = total_bytes / 1024 / 1024
        except Exception:
            total_bytes = 0
            total_mb = 0
        curl_exe = shutil.which("curl.exe") or shutil.which("curl")
        use_parallel = bool(curl_exe and sys.platform == "win32" and total_bytes > 20 * 1024 * 1024)

        def show_progress(downloaded_mb):
            elapsed = max(0.1, time.time() - start_time)
            # Overall average speed - stable, does not crash on one slow poll
            avg_speed = downloaded_mb / elapsed
            if total_mb > 0:
                pct = min(99, int(downloaded_mb * 100 // total_mb))
                self.set_step(step_idx, pct, f"{pct}%", "blue")
                self.update_download_info(downloaded_mb, total_mb, avg_speed, filename)
                self.set_progress(overall_start + (overall_end - overall_start) * pct // 100)
            else:
                self.update_download_info(downloaded_mb, 0, avg_speed, filename)

        if use_parallel:
            n = 4
            chunk = total_bytes // n
            parts = [Path(f"{dest}.part{i}") for i in range(n)]
            for part in parts:
                if part.exists():
                    try:
                        part.unlink()
                    except PermissionError:
                        if sys.platform == "win32":
                            run_hidden(["taskkill", "/F", "/IM", "curl.exe"])
                            time.sleep(2)
                            try:
                                part.unlink()
                            except Exception:
                                pass
            procs = []
            for i in range(n):
                s = i * chunk
                e = s + chunk - 1 if i < n - 1 else total_bytes - 1
                procs.append(subprocess.Popen(
                    [curl_exe, "-4", "--http1.1", "-L", "--fail", "--retry", "3", "--retry-delay", "5",
                     "--retry-all-errors", "--connect-timeout", "60",
                     "-r", f"{s}-{e}", "-o", str(parts[i]), url],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                ))
            ok = True
            while any(proc.poll() is None for proc in procs):
                downloaded_mb = sum(part.stat().st_size for part in parts if part.exists()) / 1024 / 1024
                show_progress(downloaded_mb)
                time.sleep(0.5)
            for i, proc in enumerate(procs):
                # v33: each part must be its own chunk size. If the server
                # ignores Range requests it sends the WHOLE file per part,
                # and the old >= 0.99 check passed a 4x-too-big file.
                expected_part = chunk if i < n - 1 else total_bytes - chunk * (n - 1)
                part_size = parts[i].stat().st_size if parts[i].exists() else 0
                if proc.returncode != 0 or part_size == 0 or abs(part_size - expected_part) > 1024 * 1024:
                    self.log_msg(f"Parallel chunk {i+1}/4 failed (code {proc.returncode}, size {part_size} vs expected {expected_part}), will fall back to single download.")
                    ok = False
            if ok:
                # Merge parts in order
                with open(dest_path, "wb") as out:
                    for part in parts:
                        with open(part, "rb") as f:
                            shutil.copyfileobj(f, out)
                        part.unlink()
                # v33: exact size check, both directions - a 4x-too-big
                # merged file must NOT pass.
                if abs(dest_path.stat().st_size - total_bytes) <= max(1024 * 1024, total_bytes // 100):
                    if mark_done:
                        self.step_done(step_idx)
                    return
                self.log_msg(f"Merged file size is wrong ({dest_path.stat().st_size} vs expected {total_bytes}), falling back to single download.")
                if dest_path.exists():
                    dest_path.unlink()
            else:
                for part in parts:
                    if part.exists():
                        part.unlink()
            # Fall through to single download below

        # Single download: curl with retry + resume, then urllib fallback
        curl_ok = False
        if curl_exe and sys.platform == "win32":
            for attempt in range(1, 4):
                if attempt > 1:
                    self.log_msg(f"Download retry {attempt}/3, resuming...")
                    time.sleep(3)
                proc = subprocess.Popen(
                    [curl_exe, "-4", "--http1.1", "-L", "--fail", "--retry", "3", "--retry-delay", "5",
                     "--retry-all-errors", "--connect-timeout", "60", "-C", "-", "-o", str(dest), url],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                while proc.poll() is None:
                    size_mb = dest_path.stat().st_size / 1024 / 1024 if dest_path.exists() else 0
                    show_progress(size_mb)
                    time.sleep(0.5)
                if proc.returncode == 0 and dest_path.exists() and dest_path.stat().st_size > 0:
                    if total_bytes == 0 or abs(dest_path.stat().st_size - total_bytes) <= max(1024 * 1024, total_bytes // 100):
                        curl_ok = True
                        break
                self.log_msg(f"curl attempt {attempt} failed (code {proc.returncode}), retrying...")
            if not curl_ok:
                self.log_msg("curl failed 3 times, falling back to slower built-in download...")
                if dest_path.exists():
                    dest_path.unlink()
        if curl_ok:
            if mark_done:
                self.step_done(step_idx)
            return
        # Fallback: urllib - slower, but it worked in v11/v12
        def reporthook(block_num, block_size, total_size):
            nonlocal total_mb
            downloaded = block_num * block_size
            if total_size > 0:
                total_mb = total_size / 1024 / 1024
                downloaded_mb = downloaded / 1024 / 1024
                show_progress(downloaded_mb)
        urllib.request.urlretrieve(url, str(dest), reporthook=reporthook)
        if mark_done:
            self.step_done(step_idx)

    def url_exists(self, url):
        """v34: quick HEAD check - does this URL exist? Used to find the
        latest Android 17 image revision without downloading anything."""
        curl_exe = shutil.which("curl.exe") or shutil.which("curl")
        if curl_exe and sys.platform == "win32":
            r = subprocess.run([curl_exe, "-4", "--http1.1", "-I", "--fail", "--connect-timeout", "15", url],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=subprocess.CREATE_NO_WINDOW)
            return r.returncode == 0
        try:
            req = urllib.request.Request(url, method="HEAD")
            with urllib.request.urlopen(req, timeout=15):
                return True
        except Exception:
            return False

    def write_image_package_xml(self, img_dir, revision):
        """v34: write the package.xml sdkmanager/avdmanager need to treat
        a manually-downloaded image as installed. Format copied from the
        image's own package.xml (same fields Google ships)."""
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<ns2:repository xmlns:ns2="http://schemas.android.com/repository/android/common/02" xmlns:ns3="http://schemas.android.com/repository/android/common/01" xmlns:ns4="http://schemas.android.com/repository/android/generic/01" xmlns:ns5="http://schemas.android.com/repository/android/generic/02" xmlns:ns6="http://schemas.android.com/sdk/android/repo/repository2/04" xmlns:ns7="http://schemas.android.com/sdk/android/repo/repository2/01" xmlns:ns8="http://schemas.android.com/sdk/android/repo/repository2/02" xmlns:ns9="http://schemas.android.com/sdk/android/repo/repository2/03" xmlns:ns10="http://schemas.android.com/sdk/android/repo/addon2/01" xmlns:ns11="http://schemas.android.com/sdk/android/repo/addon2/02" xmlns:ns12="http://schemas.android.com/sdk/android/repo/addon2/03" xmlns:ns13="http://schemas.android.com/sdk/android/repo/addon2/04" xmlns:ns14="http://schemas.android.com/sdk/android/repo/sys-img2/05" xmlns:ns15="http://schemas.android.com/sdk/android/repo/sys-img2/04" xmlns:ns16="http://schemas.android.com/sdk/android/repo/sys-img2/03" xmlns:ns17="http://schemas.android.com/sdk/android/repo/sys-img2/02" xmlns:ns18="http://schemas.android.com/sdk/android/repo/sys-img2/01">
  <localPackage path="system-images;android-37.0;google_apis_playstore_ps16k;x86_64" obsolete="false">
    <type-details xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:type="ns14:sysImgDetailsType">
      <api-level>37</api-level>
      <tag>
        <id>google_apis_playstore</id>
        <display>Google APIs PlayStore</display>
      </tag>
      <tag>
        <id>page_size_16kb</id>
        <display>Page Size 16KB</display>
      </tag>
      <vendor>
        <id>google</id>
        <display>Google Inc.</display>
      </vendor>
      <abi>x86_64</abi>
      <abis>x86_64</abis>
      <translatedAbis>arm64-v8a</translatedAbis>
    </type-details>
    <revision>
      <major>{revision}</major>
    </revision>
    <display-name>16 KB Page Size Google Play Intel x86_64 Atom System Image</display-name>
    <uses-license ref="android-sdk-license" />
    <dependencies>
      <dependency path="emulator">
        <min-revision>
          <major>36</major>
          <minor>5</minor>
          <micro>11</micro>
        </min-revision>
      </dependency>
    </dependencies>
  </localPackage>
</ns2:repository>"""
        (img_dir / "package.xml").write_text(xml, encoding="utf-8")

    def download_android_image(self):
        """v34: download the Android 17 Play Store image directly with
        curl (fast, parallel) instead of sdkmanager's slow Java download.
        sdkmanager downloaded at 0.34 MB/s; curl hits 10+ MB/s on the
        same connection. Tries image revisions from high to low until one
        works, then extracts it and writes package.xml so
        sdkmanager/avdmanager treat it as installed.
        Returns True if the image is ready, False otherwise."""
        img_dir = SDK / "system-images" / "android-37.0" / "google_apis_playstore_ps16k" / "x86_64"
        if (img_dir / "system.img").exists():
            self.log_msg("Android 17 image is already installed.")
            return True
        # Clean up the empty leftover folder from the 4KB image, if any
        stray = SDK / "system-images" / "android-37.0" / "google_apis_playstore"
        if stray.exists() and not (stray / "x86_64" / "system.img").exists():
            shutil.rmtree(stray, ignore_errors=True)
            self.log_msg("Removed the empty leftover image folder.")
        zip_path = Path(os.path.expanduser("~")) / "Downloads" / "android17-playstore-ps16k.zip"
        base = "https://dl.google.com/android/repository/sys-img/google_apis_playstore/x86_64-playstore-ps16k-37.0_r{:02d}.zip"
        found_url = None
        found_rev = None
        for rev in range(10, 0, -1):
            url = base.format(rev)
            if self.url_exists(url):
                found_url = url
                found_rev = rev
                break
        if not found_url:
            self.log_msg("Could not find the Android 17 image on Google's server.")
            return False
        self.log_msg(f"Found Android 17 image, revision r{found_rev:02d}. Downloading it fast with curl...")
        try:
            self.download_with_progress(found_url, str(zip_path), 5, 50, 85, mark_done=False)
        except Exception as e:
            self.log_msg(f"Fast image download failed: {e}")
            if zip_path.exists():
                zip_path.unlink(missing_ok=True)
            return False
        if not self.verify_zip(zip_path):
            self.log_msg("Downloaded image is damaged. Deleting it.")
            zip_path.unlink(missing_ok=True)
            return False
        # Extract: the zip has a top-level x86_64/ folder
        import zipfile
        tmp_dir = Path(os.path.expanduser("~")) / "Downloads" / "android17-image-temp"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
        tmp_dir.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(zip_path, "r") as z:
                z.extractall(tmp_dir)
        except Exception as e:
            self.log_msg(f"Could not extract the image: {e}")
            shutil.rmtree(tmp_dir, ignore_errors=True)
            zip_path.unlink(missing_ok=True)
            return False
        src = tmp_dir / "x86_64"
        if not src.exists() or not (src / "system.img").exists():
            self.log_msg("The downloaded image does not look right (no system.img inside).")
            shutil.rmtree(tmp_dir, ignore_errors=True)
            zip_path.unlink(missing_ok=True)
            return False
        img_dir.parent.mkdir(parents=True, exist_ok=True)
        if img_dir.exists():
            shutil.rmtree(img_dir)
        shutil.move(str(src), str(img_dir))
        shutil.rmtree(tmp_dir, ignore_errors=True)
        zip_path.unlink(missing_ok=True)  # delete the zip after extracting
        self.write_image_package_xml(img_dir, found_rev)
        self.log_msg(f"Android 17 Play Store image installed (revision r{found_rev:02d}).")
        return True

    def verify_zip(self, zip_path):
        """v33: check a downloaded zip is complete before extracting it.
        Returns True if the zip is intact, False otherwise."""
        import zipfile
        try:
            with zipfile.ZipFile(zip_path, "r") as z:
                bad = z.testzip()
                if bad:
                    self.log_msg(f"Zip file is damaged (bad entry: {bad}).")
                    return False
            return True
        except Exception as e:
            self.log_msg(f"Zip file cannot be opened: {e}")
            return False

    def ensure_java(self):
        """sdkmanager needs Java. v19 FIX: the Android 17 download failed
        3 times with 'ERROR: JAVA_HOME is not set and no java command
        could be found in your PATH' - the PC had no Java at all, and
        the setup never installed it. Now the setup downloads the free
        Eclipse Temurin JRE 17 (43 MB, portable zip, no installer) and
        uses it for sdkmanager. Returns the JRE folder, or None."""
        java_exe = JRE_DIR / "bin" / "java.exe"
        if java_exe.exists():
            self.log_msg("Java is already installed.")
            return JRE_DIR
        sys_java = shutil.which("java")
        if sys_java:
            self.log_msg(f"Java is already installed: {sys_java}")
            return None
        self.log_msg("Java was not found. Downloading Java 17 (43 MB, free) ...")
        tmp_zip = Path(os.path.expanduser("~")) / "Downloads" / "temurin-jre17.zip"
        self.download_with_progress(JAVA_URL, str(tmp_zip), 3, 30, 37)
        if not self.verify_zip(tmp_zip):
            self.log_msg("Java download is damaged, deleting it. Click Install again to retry.")
            tmp_zip.unlink(missing_ok=True)
            return None
        import zipfile
        temp_dir = Path(os.path.expanduser("~")) / "Downloads" / "temurin-temp"
        if temp_dir.exists():
            shutil.rmtree(temp_dir)
        with zipfile.ZipFile(tmp_zip, "r") as z:
            z.extractall(temp_dir)
        tmp_zip.unlink(missing_ok=True)  # v33: delete the zip after extracting
        # Zip contains one top folder, e.g. jdk-17.0.21.1-jre
        inner = next(temp_dir.iterdir())
        if JRE_DIR.exists():
            shutil.rmtree(JRE_DIR)
        shutil.move(str(inner), str(JRE_DIR))
        shutil.rmtree(temp_dir, ignore_errors=True)
        if (JRE_DIR / "bin" / "java.exe").exists():
            self.log_msg("Java 17 is installed.")
            return JRE_DIR
        self.log_msg("Java install failed, continuing anyway - sdkmanager may fail.")
        return None

    def java_env(self):
        """Environment for sdkmanager: JAVA_HOME + PATH point at our JRE,
        plus IPv4-only for VPN stability."""
        import os as _os
        env = dict(_os.environ)
        env["JAVA_TOOL_OPTIONS"] = "-Djava.net.preferIPv4Stack=true"
        jre = JRE_DIR if (JRE_DIR / "bin" / "java.exe").exists() else None
        if jre:
            env["JAVA_HOME"] = str(jre)
            env["PATH"] = str(jre / "bin") + ";" + env.get("PATH", "")
        return env

    def do_setup(self):
        self.reset_steps()
        self.reset_download_info()
        self.set_status("Setup is running...", "blue")
        sdkmanager = SDK / "cmdline-tools" / "latest" / "bin" / "sdkmanager.bat"
        avdmanager = SDK / "cmdline-tools" / "latest" / "bin" / "avdmanager.bat"

        # Step 0: Python - if this app is running, Python is already installed, so mark it Done
        # If Python was missing, auto_setup.ps1 installs it before this app ever opens
        self.step_start(0)
        self.log_msg("[0/6] Checking Python...")
        self.log_msg(f"Python: {sys.version.split()[0]} - already installed, no download needed.")
        self.step_done(0)
        self.set_progress(5)

        # Step 1: Fast virtualization check - do NOT use Get-ComputerInfo, it is slow
        self.step_start(1)
        self.log_msg("[1/6] Checking virtualization (fast check)...")
        self.set_progress(5)
        # v33: Win32_Processor.VirtualizationFirmwareEnabled often
        # reports False once Hyper-V / WHPX is already running, even
        # though virtualization works fine. Also check HypervisorPresent
        # - if EITHER is True, virtualization is OK.
        r = run_powershell_hidden("(Get-CimInstance Win32_Processor).VirtualizationFirmwareEnabled; (Get-CimInstance Win32_ComputerSystem).HypervisorPresent")
        self.log_msg(f"Virtualization: {r.stdout.strip() or 'Could not be checked, continuing...'}")
        if "True" not in r.stdout and "False" in r.stdout:
            self.step_fail(1, "Failed")
            self.set_status("Virtualization is OFF in BIOS", "red")
            self.log_msg("Go to BIOS, turn on SVM / VT-x, then click Install again.")
            messagebox.showwarning("Virtualization OFF", "Virtualization is OFF in BIOS.\nRestart your PC, go to BIOS and turn on SVM / VT-x.")
            self.setup_running = False
            return
        self.step_done(1)
        self.set_progress(15)

        # Step 2: Windows features
        self.step_start(2)
        self.log_msg("[2/6] Turning on Windows Hypervisor Platform...")
        self.set_step(2, 50, "Running...", "blue")
        # v33: the old code enabled Microsoft-Hyper-V-Hypervisor, a
        # feature name that does not exist on Windows Home, and never
        # checked the result, so Step 2 always said Done. The emulator
        # needs HypervisorPlatform (Windows Hypervisor Platform).
        run_powershell_hidden("Enable-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform -All -NoRestart | Out-Null; Enable-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform -All -NoRestart | Out-Null")
        check = run_powershell_hidden("(Get-WindowsOptionalFeature -Online -FeatureName HypervisorPlatform).State")
        if "Enabled" in check.stdout:
            self.step_done(2)
            self.log_msg("Windows Hypervisor Platform is turned on.")
        else:
            self.step_fail(2, "Failed")
            self.log_msg("Windows Hypervisor Platform could NOT be turned on. This needs admin rights - run Setup.exe as administrator, then click Install again.")
            self.after(0, lambda: messagebox.showerror("Windows Feature Failed", "Windows Hypervisor Platform could not be turned on.\n\nRight-click Setup.exe and choose 'Run as administrator', then click Install again."))
            self.setup_running = False
            return
        self.set_progress(30)

        # Step 3: Java first (sdkmanager cannot run without it), then SDK Tools
        self.step_start(3)
        self.log_msg("[3/6] Checking Java (sdkmanager needs it)...")
        try:
            self.ensure_java()
        except Exception as e:
            self.log_msg(f"Java download failed: {e} - continuing, sdkmanager may fail.")
        self.log_msg("[3/6] Downloading SDK Tools (150 MB)...")
        if not sdkmanager.exists():
            try:
                tmp_zip = Path(os.path.expanduser("~")) / "Downloads" / "cmdtools.zip"
                tmp_zip.parent.mkdir(parents=True, exist_ok=True)
                self.download_with_progress("https://dl.google.com/android/repository/commandlinetools-win-13114758_latest.zip", str(tmp_zip), 3, 30, 45)
                if not self.verify_zip(tmp_zip):
                    raise RuntimeError("SDK Tools download is damaged (zip test failed). Click Install again to retry.")
                import zipfile
                temp_dir = SDK / "cmdline-tools" / "temp"
                with zipfile.ZipFile(tmp_zip, "r") as z:
                    z.extractall(temp_dir)
                tmp_zip.unlink(missing_ok=True)  # v33: delete the zip after extracting
                dest = SDK / "cmdline-tools" / "latest"
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.move(str(temp_dir / "cmdline-tools"), str(dest))
                shutil.rmtree(temp_dir, ignore_errors=True)
                self.log_msg("SDK tools are ready.")
            except Exception as e:
                self.step_fail(3, "Failed")
                self.log_msg(f"SDK download failed: {e}")
                self.after(0, lambda: messagebox.showerror("Download Failed", f"SDK Tools download failed:\n{e}"))
                self.setup_running = False
                return
        else:
            self.step_done(3)
            self.log_msg("SDK tools are already installed.")
        self.set_progress(45)

        # Step 4: Accept Licenses
        self.step_start(4)
        self.log_msg("[4/6] Accepting licenses...")
        self.set_step(4, 50, "Running...", "blue")
        if sdkmanager.exists():
            p1 = subprocess.Popen(["powershell", "-Command", "1..30 | ForEach-Object { 'y' }"], stdout=subprocess.PIPE, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
            subprocess.run([str(sdkmanager), "--licenses"], stdin=p1.stdout, capture_output=True, env=self.java_env(),
                           creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0)
        self.step_done(4)
        self.set_progress(50)

        # Step 5: Download Android 17 (2.1 GB) - show real progress by polling the download size
        self.step_start(5)
        self.log_msg("[5/6] Downloading Android 17 (2.1 GB)... This is the longest step.")
        self.set_status("Downloading Android 17...", "blue")
        # v34: download the image FAST with curl first (sdkmanager's Java
        # download ran at 0.34 MB/s; curl hits 10+ MB/s on the same line).
        image_ok = self.download_android_image()
        if sdkmanager.exists():
            # v17 FIX: sdkmanager failed once and the whole setup stopped.
            # Now it retries 3 times automatically, and shows the REAL
            # sdkmanager error in the log + popup instead of a generic message.
            # Attempt 1 installs emulator + platform-tools (small, quick).
            # Attempts 2-3 install only what is still missing.
            target = SDK / "system-images" / "android-37.0"
            temp_dir = SDK / "temp"
            android_ok = False
            last_lines = []
            for attempt in range(1, 4):
                if attempt > 1:
                    self.log_msg(f"Android 17 download retry {attempt}/3, waiting 5 seconds...")
                    self.set_step(5, 5, f"Retry {attempt}/3...", "blue")
                    time.sleep(5)
                # What is still missing? Check the real folders, not guesses.
                tools_ok = (SDK / "emulator" / "emulator.exe").exists() and (SDK / "platform-tools" / "adb.exe").exists()
                image_ok = (SDK / "system-images" / "android-37.0" / "google_apis_playstore_ps16k" / "x86_64" / "system.img").exists()
                if tools_ok and image_ok:
                    android_ok = True
                    break
                pkgs = []
                if not tools_ok:
                    pkgs += ["emulator", "platform-tools"]
                if not image_ok:
                    pkgs += [IMAGE]
                expected_mb = (500 if "emulator" in pkgs else 0) + (50 if "platform-tools" in pkgs else 0) + (2100 if IMAGE in pkgs else 0)
                self.log_msg(f"Downloading Android 17, attempt {attempt}/3: {' '.join(pkgs)}")
                # v20 FIX for the freeze: sdkmanager output used to go to a
                # PIPE that nobody read while it ran. The pipe filled up,
                # sdkmanager blocked, and the download froze at 5% with
                # 0.0 MB - exactly what the user saw. Output now goes to
                # a log file, which can never block a running program.
                sdk_log = Path(os.path.expanduser("~")) / "Downloads" / "sdkmanager.log"
                log_file = open(sdk_log, "w", encoding="utf-8", errors="ignore")
                baseline_mb = self.folder_size_mb(SDK)
                proc = subprocess.Popen(
                    [str(sdkmanager)] + pkgs,
                    stdout=log_file, stderr=subprocess.STDOUT, text=True,
                    env=self.java_env(),
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
                )
                dl_start = time.time()
                while proc.poll() is None:
                    # How much the whole SDK folder grew since this attempt
                    # started - covers temp, system-images, emulator and
                    # platform-tools, wherever sdkmanager writes.
                    size_mb = max(0, self.folder_size_mb(SDK) - baseline_mb)
                    now = time.time()
                    elapsed = max(0.1, now - dl_start)
                    speed_mbps = size_mb / elapsed if size_mb > 0 else 0
                    pct = min(99, size_mb * 100 // expected_mb) if size_mb > 0 else 5
                    self.set_step(5, pct, f"{pct}%", "blue")
                    self.update_download_info(float(size_mb), float(expected_mb), float(speed_mbps), "Android 17 - google_apis_playstore_ps16k x86_64")
                    self.set_progress(50 + pct * 35 // 100)
                    time.sleep(2)
                log_file.close()
                # Read the last lines of the sdkmanager log for errors
                last_lines = []
                try:
                    with open(sdk_log, encoding="utf-8", errors="ignore") as lf:
                        for line in lf:
                            if line.strip():
                                last_lines.append(line.rstrip())
                                last_lines = last_lines[-20:]
                except OSError:
                    pass
                if proc.returncode == 0:
                    # Re-check the real folders - sdkmanager may report
                    # success while a package is still missing.
                    tools_ok = (SDK / "emulator" / "emulator.exe").exists() and (SDK / "platform-tools" / "adb.exe").exists()
                    image_ok = (SDK / "system-images" / "android-37.0" / "google_apis_playstore_ps16k" / "x86_64" / "system.img").exists()
                    if tools_ok and image_ok:
                        android_ok = True
                        break
                    self.log_msg("sdkmanager finished but something is still missing, retrying...")
                else:
                    self.log_msg(f"Android 17 attempt {attempt} failed (code {proc.returncode}).")
            if not android_ok:
                self.step_fail(5, "Failed")
                detail = "\n".join(last_lines[-8:]) if last_lines else "No error output from sdkmanager."
                self.log_msg(f"Android 17 failed after 3 attempts. Last output:\n{detail}")
                self.after(0, lambda: messagebox.showerror(
                    "Download Failed",
                    "Android 17 download failed after 3 tries.\n\n"
                    "Last error from Google's downloader:\n" + detail +
                    "\n\nCheck the Setup Log above for the full error, then click Install again."
                ))
                self.setup_running = False
                return
        self.step_done(5)
        # v33: the old image (google_apis_ps16k, NO Play Store) is no
        # longer used. Delete it to free ~5.5 GB of disk.
        old_img_dir = SDK / "system-images" / "android-37.0" / "google_apis_ps16k"
        if old_img_dir.exists():
            shutil.rmtree(old_img_dir, ignore_errors=True)
            self.log_msg("Old image without Play Store deleted (freed ~5.5 GB).")
        self.set_progress(85)

        # Step 6: Create Mobile (AVD)
        # v22 FIX: the mobile was NEVER created, but Step 6 showed Done.
        # avdmanager needs Java (this PC has none in PATH, only our JRE),
        # it asks "custom hardware profile?" and waits for an answer, and
        # the old code never checked its result. Now: Java env is passed,
        # "no" is answered to the prompt, output is logged, the result is
        # checked, and the AVD file must actually exist afterwards.
        self.step_start(6)
        self.log_msg("[6/6] Creating mobile (AVD)...")
        self.set_step(6, 50, "Running...", "blue")
        # v33: the image changed to the Play Store one, so EVERY old
        # mobile points at the old image. Delete them all first, then
        # create the selected one fresh from the new image.
        for _name in list(DEVICES.values()) + [{"avd": "AhmarPhone_17_API37"}]:
            _ini = Path(os.path.expanduser("~")) / ".android" / "avd" / f"{_name['avd']}.ini"
            if _ini.exists():
                self.log_msg(f"Removing the old {_name['avd']} mobile...")
                if avdmanager.exists():
                    kw = {}
                    if sys.platform == "win32":
                        kw["creationflags"] = subprocess.CREATE_NO_WINDOW
                    subprocess.run([str(avdmanager), "delete", "avd", "-n", _name["avd"]],
                                   capture_output=True, text=True, env=self.java_env(), **kw)
        avd_ini = Path(os.path.expanduser("~")) / ".android" / "avd" / f"{self.current_avd()}.ini"
        avd_ok = False
        avd_last = []
        if avdmanager.exists():
            for avd_attempt in range(1, 3):
                self.log_msg(f"Creating mobile ({self.current_device()['label']}), attempt {avd_attempt}/2...")
                kw = {}
                if sys.platform == "win32":
                    kw["creationflags"] = subprocess.CREATE_NO_WINDOW
                r = subprocess.run(
                    [str(avdmanager), "create", "avd", "-n", self.current_avd(),
                     "-k", IMAGE, "-d", "pixel_7", "--force"],
                    input="no\n", capture_output=True, text=True,
                    env=self.java_env(), **kw)
                avd_last = [ln.rstrip() for ln in (r.stdout + r.stderr).splitlines() if ln.strip()][-10:]
                for ln in avd_last:
                    self.log_msg(ln)
                if r.returncode == 0 and avd_ini.exists():
                    avd_ok = True
                    break
                self.log_msg(f"Mobile creation attempt {avd_attempt} failed (code {r.returncode}).")
            if avd_ok:
                dst_config = Path(os.path.expanduser("~")) / ".android" / "avd" / f"{self.current_avd()}.avd" / "config.ini"
                if dst_config.parent.exists():
                    dst_config.write_text(self.device_config_text(), encoding="utf-8")
                    self.log_msg(f"Mobile config applied for {self.current_device()['label']}.")
                # v35: never show Done with a broken mobile. The config
                # must point at an image folder that actually exists.
                img_sysdir = SDK / IMAGE.replace(";", "/")
                if not (img_sysdir / "system.img").exists():
                    avd_ok = False
                    avd_last = [f"Image folder is missing: {img_sysdir}",
                                "The Android 17 image did not install. Run Install again."]
        if not avd_ok:
            self.step_fail(6, "Failed")
            detail = "\n".join(avd_last) if avd_last else "No output from avdmanager."
            self.log_msg(f"Mobile creation failed. Last output:\n{detail}")
            self.after(0, lambda: messagebox.showerror(
                "Mobile Creation Failed",
                "The mobile (AVD) could not be created.\n\n"
                "Last output from the creator:\n" + detail +
                "\n\nCheck the Setup Log above, then click Install again."))
            self.setup_running = False
            return
        self.step_done(6)
        self.set_progress(100)
        self.setup_running = False
        self.log_msg("Setup complete!")
        if self.auto_mode:
            # v20 ONE-CLICK: no more clicks. The mobile starts by itself.
            self.set_status("Setup complete - Starting mobile...", "green")
            self.log_msg("Starting mobile automatically...")
            self.start_mobile()
        else:
            self.set_status("Setup complete - Click Start Mobile", "green")
            self.after(0, lambda: messagebox.showinfo("Done", "Setup is complete.\nNow click Start Mobile."))

    def ask_uninstall(self):
        ok = messagebox.askyesno(
            "Fully Uninstall?",
            "This will delete everything:\n\n"
            "- The mobile (AVD) and all its apps / data\n"
            "- The Android 17 image (~2.1 GB)\n"
            "- Desktop and Start Menu shortcuts\n"
            "- The AhmarPhone 17 folder in Program Files\n\n"
            "This cannot be undone. To install again, the 2.1 GB download will be needed.\n\n"
            "Are you sure you want to uninstall?",
        )
        if ok:
            threading.Thread(target=self.do_uninstall, daemon=True).start()

    def do_uninstall(self):
        self.set_status("Uninstalling...", "red")
        self.set_progress(10)
        self.log_msg("=== Fully Uninstall started ===")
        self.uninstall_failures = []
        # v33: deleting the Program Files folder and the HKLM registry
        # keys needs admin rights. Warn honestly if we do not have them.
        try:
            import ctypes
            _is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:
            _is_admin = False
        if not _is_admin:
            self.log_msg("WARNING: this app is not running as admin - the Program Files folder and registry entries may not be deleted.")
            self.after(0, lambda: messagebox.showwarning("Not Running As Admin", "The app is not running as administrator.\n\nThe Program Files folder and registry entries may be left behind. For a full uninstall, right-click the AhmarPhone 17 shortcut and choose 'Run as administrator', then uninstall again."))
        # 1. Stop the mobile (our emulator only)
        self.log_msg("[1/6] Stopping the mobile...")
        self.stop_emulator()
        self.set_progress(25)

        # 2. Delete the AVD
        self.log_msg("[2/6] Deleting the mobiles (AVD)...")
        avdmanager = SDK / "cmdline-tools" / "latest" / "bin" / "avdmanager.bat"
        for d in DEVICES.values():
            if avdmanager.exists():
                # v33: avdmanager needs Java - without java_env() it fails
                # silently on a PC with no system Java, and the mobile stays.
                r = run_hidden([str(avdmanager), "delete", "avd", "-n", d["avd"]], env=self.java_env())
                if r.returncode != 0:
                    self.uninstall_failures.append(f"Could not delete the {d['label']} mobile (avdmanager code {r.returncode})")
            avd_folder = Path(os.path.expanduser("~")) / ".android" / "avd" / f"{d['avd']}.avd"
            if avd_folder.exists():
                shutil.rmtree(avd_folder, ignore_errors=True)
            avd_ini = Path(os.path.expanduser("~")) / ".android" / "avd" / f"{d['avd']}.ini"
            if avd_ini.exists():
                avd_ini.unlink(missing_ok=True)
        # Also remove the very first Pixel 7 mobile name, if it is still there
        old_folder = Path(os.path.expanduser("~")) / ".android" / "avd" / "AhmarPhone_17_API37.avd"
        if old_folder.exists():
            shutil.rmtree(old_folder, ignore_errors=True)
        old_ini2 = Path(os.path.expanduser("~")) / ".android" / "avd" / "AhmarPhone_17_API37.ini"
        if old_ini2.exists():
            old_ini2.unlink(missing_ok=True)
        self.set_progress(45)

        # 3. Uninstall the Android 17 image
        self.log_msg("[3/6] Deleting the Android 17 image (~2.1 GB)...")
        sdkmanager = SDK / "cmdline-tools" / "latest" / "bin" / "sdkmanager.bat"
        if sdkmanager.exists():
            # v33: sdkmanager needs Java too - without java_env() the
            # 2.1 GB image was silently left behind.
            r = run_hidden([str(sdkmanager), "--uninstall", IMAGE], env=self.java_env())
            if r.returncode != 0:
                self.uninstall_failures.append(f"Could not uninstall the Android 17 image (sdkmanager code {r.returncode})")
            # Also remove the image folder by hand if sdkmanager left it
            img_dir = SDK / "system-images" / "android-37.0" / "google_apis_playstore_ps16k"
            if img_dir.exists():
                shutil.rmtree(img_dir, ignore_errors=True)
            old_img_dir = SDK / "system-images" / "android-37.0" / "google_apis_ps16k"
            if old_img_dir.exists():
                shutil.rmtree(old_img_dir, ignore_errors=True)
        self.set_progress(65)

        # 4. Delete shortcuts
        self.log_msg("[4/6] Deleting shortcuts...")
        desktop = Path(os.path.expanduser("~")) / "Desktop" / "AhmarPhone 17.lnk"
        if desktop.exists():
            desktop.unlink(missing_ok=True)
        start_menu = Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "AhmarPhone 17"
        if start_menu.exists():
            shutil.rmtree(start_menu, ignore_errors=True)
        self.set_progress(80)

        # 5. Delete registry entries
        self.log_msg("[5/6] Deleting registry entries...")
        run_powershell_hidden("Remove-Item -Path 'HKLM:\\Software\\AhmarPhone17' -Recurse -Force -ErrorAction SilentlyContinue; Remove-Item -Path 'HKLM:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\AhmarPhone17' -Recurse -Force -ErrorAction SilentlyContinue")
        _reg = run_powershell_hidden("Test-Path 'HKLM:\\Software\\AhmarPhone17'")
        if "True" in _reg.stdout:
            self.uninstall_failures.append("Could not delete the registry entries (needs admin rights)")
        self.set_progress(90)

        # 6. Delete the app folder itself with a cleanup batch file that runs after the app closes
        self.log_msg("[6/6] Deleting the app folder...")
        self.set_progress(100)
        # v33: the old cleanup file deleted whatever folder BASE was -
        # if someone ran app.py straight from Downloads and clicked
        # uninstall, it deleted Downloads. Only allow it when the app
        # is installed under Program Files.
        _base_ok = "program files" in str(BASE).lower()
        if _base_ok:
            cleanup = Path(os.environ.get("TEMP", str(BASE))) / "ahmar_uninstall_cleanup.bat"
            cleanup.write_text(
                f"@echo off\ntimeout /t 2 /nobreak >nul\n"
                f'rmdir /s /q "{BASE}"\n'
                f'del "%~f0"\n',
                encoding="utf-8",
            )
            kwargs = {}
            if sys.platform == "win32":
                kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
            subprocess.Popen(["cmd", "/c", str(cleanup)], **kwargs)
        else:
            self.uninstall_failures.append(f"App folder was NOT deleted (the app is not installed under Program Files - it is in {BASE}). Delete that folder by hand if you want it gone.")
        # v33: report honestly - never claim success when parts failed.
        if getattr(self, "uninstall_failures", []):
            self.log_msg("Uninstall finished WITH PROBLEMS:")
            for _f in self.uninstall_failures:
                self.log_msg(" - " + _f)
            self.set_status("Uninstall finished with problems - see log", "red")
            _msg = "Uninstall finished, but some parts could NOT be deleted:\n\n" + "\n".join("- " + _f for _f in self.uninstall_failures) + "\n\nRun the app as administrator and uninstall again to finish it."
            self.after(0, lambda m=_msg: messagebox.showwarning("Uninstall Incomplete", m))
        else:
            self.log_msg("Fully Uninstall complete! The app is closing.")
            self.set_status("Uninstall complete", "green")
            self.after(0, lambda: messagebox.showinfo("Uninstall Complete", "Everything has been deleted:\nMobile, Android 17 image, shortcuts and the app folder.\n\nThe app is now closing."))
        self.after(0, self.destroy)

    def wipe_and_cold_boot(self):
        """v30: the mobile is stuck on the G logo for 10 minutes.
        Kill it, wipe its data (factory reset) and cold-boot it.
        All apps and data inside the mobile are deleted, Android 17
        itself is NOT downloaded again."""
        emu = SDK / "emulator" / "emulator.exe"
        if not emu.exists():
            messagebox.showwarning("Install First", "Emulator was not found.\nClick Install / Setup first.")
            return
        avd_ini = Path(os.path.expanduser("~")) / ".android" / "avd" / f"{self.current_avd()}.ini"
        if not avd_ini.exists():
            # v33: no phone yet - just start it, start_mobile creates it
            self.log_msg("No mobile yet - starting it, it will be created first...")
            self.start_mobile()
            return
        if not messagebox.askyesno(
            "Wipe Data & Cold Boot",
            f"This will DELETE all apps and data inside the {self.current_device()['label']} mobile\n"
            "(a factory reset) and start it fresh.\n\nAndroid 17 will NOT be downloaded again.\n\nContinue?"
        ):
            return
        self.log_msg("Stopping the mobile...")
        self.stop_emulator()
        # v32: also delete the mobile's data files by hand, so a corrupt
        # boot can never survive the wipe. They are recreated on boot.
        avd_dir = Path(os.path.expanduser("~")) / ".android" / "avd" / f"{self.current_avd()}.avd"
        for name in ("userdata-qemu.img", "userdata.img", "cache.img", "userdata-qemu.img.qcow2"):
            f = avd_dir / name
            try:
                if f.exists():
                    f.unlink()
                    self.log_msg(f"Deleted old data file: {name}")
            except OSError:
                pass
        snap = avd_dir / "snapshots"
        if snap.exists():
            shutil.rmtree(snap, ignore_errors=True)
        self.wipe_next = True
        self.log_msg("Wiping mobile data and cold booting - first boot takes 2-3 minutes...")
        self.set_status("Wiping data and cold booting...", "blue")
        threading.Thread(target=self._start_mobile_worker, daemon=True).start()

    def save_boot_log_silent(self):
        """v32: same as save_boot_log but silent, for the worker thread."""
        adb = SDK / "platform-tools" / "adb.exe"
        out = Path(os.path.expanduser("~")) / "Downloads" / "boot-log.txt"
        if not adb.exists():
            return
        try:
            r = run_hidden([str(adb), "-s", "emulator-5554", "logcat", "-d", "-v", "time"], shell=False)
            log_text = r.stdout if r.stdout.strip() else "No logcat output - the mobile may not be running.\n"
        except Exception as e:
            log_text = f"Could not read logcat: {e}\n"
        try:
            pr = run_hidden([str(adb), "-s", "emulator-5554", "shell", "getprop"], shell=False)
            props = pr.stdout or ""
        except Exception:
            props = ""
        out.write_text("=== LOGCAT (last boot) ===\n" + log_text + "\n=== GETPROP ===\n" + props, encoding="utf-8", errors="ignore")
        self.log_msg("Boot log saved to Downloads\\boot-log.txt.")

    def save_boot_log(self):
        """v32: save the mobile's own boot log (logcat) plus its boot
        flags to Downloads\\boot-log.txt. The emulator.log only shows
        the emulator starting - the real crash is inside Android, and
        only logcat shows it. Send this file to Muse."""
        adb = SDK / "platform-tools" / "adb.exe"
        out = Path(os.path.expanduser("~")) / "Downloads" / "boot-log.txt"
        if not adb.exists():
            messagebox.showwarning("Install First", "adb was not found.\nClick Install / Setup first.")
            return
        try:
            r = run_hidden([str(adb), "-s", "emulator-5554", "logcat", "-d", "-v", "time"], shell=False)
            log_text = r.stdout if r.stdout.strip() else "No logcat output - the mobile may not be running.\n"
        except Exception as e:
            log_text = f"Could not read logcat: {e}\n"
        try:
            pr = run_hidden([str(adb), "-s", "emulator-5554", "shell", "getprop"], shell=False)
            props = pr.stdout or ""
        except Exception:
            props = ""
        try:
            out.write_text("=== LOGCAT (last boot) ===\n" + log_text + "\n=== GETPROP ===\n" + props, encoding="utf-8", errors="ignore")
            self.log_msg("Boot log saved to Downloads\\boot-log.txt - send it to Muse.")
            messagebox.showinfo("Boot Log Saved", "Boot log saved to Downloads\\boot-log.txt.\n\nPlease send that file to Muse so the real crash can be seen.")
        except OSError as e:
            messagebox.showerror("Could Not Save", f"Could not save the boot log:\n{e}")

    def stop_emulator(self):
        """v33: stop OUR emulator only. adb -s emulator-5554 emu kill
        talks to our mobile; the old code killed every qemu / emulator
        process on the PC, including someone else's (e.g. Android
        Studio's). taskkill is only a last resort if adb kill fails."""
        adb = SDK / "platform-tools" / "adb.exe"
        if adb.exists():
            run_hidden([str(adb), "-s", "emulator-5554", "emu", "kill"], shell=False)
            time.sleep(3)
            try:
                r = run_hidden([str(adb), "devices"], shell=False)
                if "emulator-5554" not in r.stdout:
                    return
            except Exception:
                return
        self.log_msg("adb kill did not stop the mobile, using taskkill as a last resort...")
        run_hidden(["taskkill", "/F", "/IM", "qemu-system-x86_64.exe"], shell=False)
        run_hidden(["taskkill", "/F", "/IM", "emulator.exe"], shell=False)
        time.sleep(2)

    def start_mobile(self):
        emu = SDK / "emulator" / "emulator.exe"
        if not emu.exists():
            messagebox.showwarning("Install First", "Emulator was not found.\nClick Install / Setup first.")
            return
        # v21: if an emulator is already running, a second one cannot
        # start (the mobile is locked). Tell the user to find its window
        # instead of silently launching a second copy that dies.
        # v27: also BRING its window to the front - the user reported
        # the mobile sits in the taskbar but never comes forward.
        # v28: the window belongs to qemu-system-x86_64, not emulator.exe.
        already = run_powershell_hidden("Get-Process qemu-system-x86_64 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id")
        if already.stdout.strip():
            self.bring_emulator_front()
            messagebox.showinfo(
                "Already Running",
                "The mobile is already running - its window has been brought to the front.\n\n"
                "If you still cannot see it, press Alt+Tab and pick the emulator window."
            )
            return
        self.set_status("Starting mobile...", "blue")
        self.log_msg("Starting mobile, first boot takes 1-2 minutes...")
        # v33: create the chosen phone first if it does not exist yet
        def _boot():
            if not self.ensure_avd_exists():
                self.set_status("Mobile could not be created - see log", "red")
                self.after(0, lambda: messagebox.showerror("Mobile Not Created", f"The {self.current_device()['label']} mobile could not be created.\n\nCheck the Setup Log above, then click Install / Setup."))
                return
            self._start_mobile_worker()
        threading.Thread(target=_boot, daemon=True).start()

    def ensure_avd_exists(self):
        """v33: switching phones in the dropdown used to break Start
        Mobile with 'Unknown AVD name', because Setup only created the
        phone picked at install time. If the chosen phone does not exist
        yet, create it now - it only takes seconds, the image is already
        downloaded. Returns True if the phone exists (or was created)."""
        avd_ini = Path(os.path.expanduser("~")) / ".android" / "avd" / f"{self.current_avd()}.ini"
        if avd_ini.exists():
            return True
        avdmanager = SDK / "cmdline-tools" / "latest" / "bin" / "avdmanager.bat"
        if not avdmanager.exists():
            self.log_msg("The mobile creator was not found. Click Install / Setup first.")
            return False
        image_dir = SDK / "system-images" / "android-37.0" / "google_apis_playstore_ps16k"
        if not image_dir.exists():
            self.log_msg("The Android 17 image was not found. Click Install / Setup first.")
            return False
        self.log_msg(f"Creating {self.current_device()['label']} (first time for this phone)...")
        self.set_status(f"Creating {self.current_device()['label']}...", "blue")
        for avd_attempt in range(1, 3):
            kw = {}
            if sys.platform == "win32":
                kw["creationflags"] = subprocess.CREATE_NO_WINDOW
            r = subprocess.run(
                [str(avdmanager), "create", "avd", "-n", self.current_avd(),
                 "-k", IMAGE, "-d", "pixel_7", "--force"],
                input="no\n", capture_output=True, text=True,
                env=self.java_env(), **kw)
            if r.returncode == 0 and avd_ini.exists():
                dst_config = Path(os.path.expanduser("~")) / ".android" / "avd" / f"{self.current_avd()}.avd" / "config.ini"
                if dst_config.parent.exists():
                    dst_config.write_text(self.device_config_text(), encoding="utf-8")
                    self.log_msg(f"Mobile config applied for {self.current_device()['label']}.")
                return True
            self.log_msg(f"Mobile creation attempt {avd_attempt} failed (code {r.returncode}).")
        return False

    def _start_mobile_worker(self):
        # v21: the old code sent ALL emulator output to DEVNULL and
        # claimed "Mobile is running" the instant it launched, even
        # when the emulator died a second later. Now output goes to a
        # log file, and "running" is only claimed when the mobile
        # actually answers. If it dies, the REAL error is shown.
        emu = SDK / "emulator" / "emulator.exe"
        adb = SDK / "platform-tools" / "adb.exe"
        # v27: the emulator remembers its last window position. If that
        # position ended up off-screen, the window opens there and only
        # shows in the taskbar. Reset it to the middle of the screen
        # before every launch, so the window always appears in front.
        try:
            user_ini = Path(os.path.expanduser("~")) / ".android" / "avd" / f"{self.current_avd()}.avd" / "emulator-user.ini"
            user_ini.parent.mkdir(parents=True, exist_ok=True)
            user_ini.write_text("window.x=500\nwindow.y=30\n", encoding="utf-8")
        except OSError:
            pass
        emu_log = Path(os.path.expanduser("~")) / "Downloads" / "emulator.log"
        log_file = open(emu_log, "w", encoding="utf-8", errors="ignore")
        kwargs = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        emu_env = dict(self.java_env())
        emu_env["ANDROID_SDK_ROOT"] = str(SDK)
        emu_env["ANDROID_AVD_HOME"] = str(Path(os.path.expanduser("~")) / ".android" / "avd")
        # v30: -wipe-data when the user pressed Wipe Data & Cold Boot
        # v33: -port 5554 (so adb always talks to OUR mobile, not
        # someone else's), 4 cores (the PC has 4 - first boot is much
        # faster), and NO -no-snapshot flags: Quick Boot stays on, so
        # after the first successful boot the phone starts in seconds.
        emu_args = [str(emu), "-avd", self.current_avd(), "-memory", "4096", "-cores", "4",
             "-port", "5554",
             "-skin", f"{self.current_device()['w']}x{self.current_device()['h']}", "-gpu", getattr(self, "gpu_mode", "auto"),
             "-no-audio", "-no-metrics"]
        if getattr(self, "wipe_next", False):
            emu_args.append("-wipe-data")
            self.wipe_next = False
            self.log_msg("Wipe requested: mobile data will be erased on this boot.")
        proc = subprocess.Popen(
            emu_args,
            stdout=log_file, stderr=subprocess.STDOUT, text=True,
            env=emu_env, **kwargs)
        waited = 0
        while waited <= 120:
            if proc.poll() is not None:
                log_file.close()
                detail = ""
                try:
                    with open(emu_log, encoding="utf-8", errors="ignore") as lf:
                        lines = [ln.rstrip() for ln in lf if ln.strip()]
                        detail = "\n".join(lines[-10:])
                except OSError:
                    pass
                self.log_msg(f"Mobile failed to start (emulator stopped, code {proc.returncode}).")
                self.set_status("Mobile failed to start - see error", "red")
                msg = (
                    "The mobile window did not appear - the emulator stopped.\n\n"
                    "Last lines from the emulator:\n" + (detail or "No output - see Downloads\\emulator.log") +
                    "\n\nIf the error says 'Unknown AVD name', the mobile was not "
                    "created - run the latest Setup.exe again. Full log: "
                    "Downloads\\emulator.log"
                )
                self.after(0, lambda m=msg: messagebox.showerror("Mobile Did Not Start", m))
                return
            if adb.exists():
                try:
                    r = run_hidden([str(adb), "devices"], shell=False)
                    if "emulator-5554" in r.stdout and "\tdevice" in r.stdout:
                        self.set_status("Mobile is running - Android is booting...", "green")
                        self.log_msg("Mobile is running - bringing its window to the front.")
                        self.bring_emulator_front()
                        # v30: adb answering does NOT mean Android finished
                        # booting. The G logo can sit frozen for 10 minutes
                        # while the system is stuck. Watch the real flag.
                        boot_waited = 0
                        while boot_waited <= 600:
                            if proc.poll() is not None:
                                log_file.close()
                                self.log_msg("Mobile stopped while booting - see Downloads\\emulator.log")
                                self.set_status("Mobile stopped while booting", "red")
                                return
                            try:
                                br = run_hidden([str(adb), "-s", "emulator-5554", "shell", "getprop", "sys.boot_completed"], shell=False)
                                if br.stdout.strip() == "1":
                                    log_file.close()
                                    self.set_status("Mobile is ready - home screen should be visible", "green")
                                    self.log_msg("Android finished booting - home screen should be visible now.")
                                    return
                            except Exception:
                                pass
                            self.set_status(f"Android is booting... {boot_waited}s", "blue")
                            time.sleep(10)
                            boot_waited += 10
                        log_file.close()
                        self.set_status("Boot is taking too long - try Wipe Data & Cold Boot", "red")
                        self.log_msg("Android did not finish booting in 10 minutes. It is probably stuck on the G logo.")
                        # v32: save the boot log automatically, so the
                        # real crash is captured instead of guessed at.
                        try:
                            self.save_boot_log_silent()
                        except Exception:
                            pass
                        msg = (
                            "The mobile is still booting after 10 minutes - it is probably stuck on the G logo.\n\n"
                            "The boot log was saved to Downloads\\boot-log.txt.\n"
                            "Please send that file to Muse so the real crash can be seen.\n\n"
                            "You can also click 'Wipe Data & Cold Boot' to factory-reset the mobile and start it fresh.\n"
                            "Android 17 will NOT be downloaded again."
                        )
                        self.after(0, lambda m=msg: messagebox.showwarning("Boot Is Stuck", m))
                        return
                except Exception:
                    pass
            self.set_status(f"Starting mobile... {waited}s (first boot takes 1-2 min)", "blue")
            time.sleep(2)
            waited += 2
        # Process is alive after 120s but adb has not seen it yet
        self.set_status("Mobile is starting - look for its window", "green")
        self.log_msg("Mobile process is alive but not fully booted yet. Look for the emulator window in the taskbar or press Alt+Tab.")

if __name__ == "__main__":
    App().mainloop()
