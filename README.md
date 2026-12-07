# Q96 Max Optimizer

A modern **PySide6** desktop utility for Kali Linux designed to inspect, monitor, control, and safely optimize a **Q96 Max** Android TV Box (2 GB RAM, Android 7 Nougat, Amlogic `p281`) over **Wireless ADB**.

## Features

- **Dashboard**: Live ADB connection status, verified Android SDK/version detection (handles TV Box builds that spoof `ro.build.version.release` on top of Android 7.1.2 / API 25), Total/Used/Available RAM, resolution, and hardware fingerprint.
- **RAM Monitor**: Real-time memory gauge and `/proc/meminfo` breakdown (Used, Available, Page Cache/Buffers, MemFree, ZRAM Swap) with automatic **3-second** non-blocking refresh.
- **App Manager**: Lists installed third-party packages (`pm list packages -f -3`), detects running processes and active launcher/IME, supports multi-select filtering, **Launch Selected**, and safe **Force Stop** after confirmation. Critical & system packages are strictly protected.
- **APK Installer**:
  - Browse `.apk` files from Kali Linux and display filename, size, and structural APK validation (`AndroidManifest.xml` binary XML + DEX/signature inspection).
  - Install (`adb install`) or update existing apps (`adb install -r`) over Wireless ADB after user confirmation, showing progress and real ADB output.
  - Browse installed third-party packages and launch apps (`adb shell monkey` with `LAUNCHER` and `LEANBACK_LAUNCHER` fallback).
- **Virtual Remote**:
  - Full replacement remote for Q96 Max over Wireless ADB (`adb shell input`):
    - **Power** (with confirmation prompt), **Menu**, **Home**, **Back**.
    - Large **D-Pad** (`Up`, `Down`, `Left`, `Right`, **Center OK**).
    - **Volume Up / Down**, **Mute**, **Previous**, **Play/Pause**, **Next**.
    - **Remote Keyboard** text input (`adb shell input text`, validated printable ASCII safely quoted with `shlex.quote` and `%s` space encoding) + **Enter** / **Backspace**.
    - **Touchpad & Mouse Mode**: interactive 16:9 touchpad mapped to the TV Box screen resolution supporting **Tap / Mouse Click** (`input touchscreen|mouse tap`), **Click-and-Drag Swipe** (`input swipe`), and quick directional swipe buttons.
- **Quick Optimize**: Disable (`0.0x`) or restore (`1.0x`) global Android animation scales, plus safe cleanup via `pm trim-caches` and `am kill-all` with accurate explanation (force-stopping apps does not permanently increase available RAM).
- **Settings & Device Control**: Check ADB status, reconnect over Wi-Fi ADB (`adb connect <IP:PORT>`), reboot the TV Box with confirmation, and inspect the live **ADB Command Audit Log**.

## Safety Guarantees

- Zero `shell=True` subprocess calls — all ADB invocations use argument lists (`subprocess.run([...], shell=False)`).
- Strict validation for Android package names, APK files, ADB targets, coordinates, and remote text input (never executes arbitrary shell commands from text input).
- Never uninstalls apps, never disables system packages, and never modifies bootloader, partitions, or firmware.
- Confirmation dialogs before APK installs, force-stops, animation changes, cleanups, power toggle, and reboots.
- Full command audit log in the UI and rotating logs under `logs/q96_optimizer.log`.

## Installation on Kali Linux

1. Ensure ADB is installed and your Q96 Max is connected over Wi-Fi ADB:
   ```bash
   sudo apt update && sudo apt install -y adb python3-venv
   adb devices
   ```
   If not yet connected:
   ```bash
   adb connect <TV_BOX_IP>:5555
   ```

2. Create a Python virtual environment and install dependencies:
   ```bash
   cd /home/hassane/Desktop/Q96
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

## Running the Application

```bash
cd /home/hassane/Desktop/Q96
.venv/bin/python main.py
```

## Running Tests

```bash
cd /home/hassane/Desktop/Q96
.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```
