# Q96 Max Optimizer

A modern **PySide6** desktop utility for Kali Linux designed to inspect, monitor, and safely optimize a **Q96 Max** Android TV Box (2 GB RAM, Android 7 Nougat, Amlogic `p281`) over **Wireless ADB**.

## Features

- **Dashboard**: Live ADB connection status, verified Android SDK/version detection (handles TV Box builds that spoof `ro.build.version.release` on top of Android 7.1.2 / API 25), Total/Used/Available RAM, resolution, and hardware fingerprint.
- **RAM Monitor**: Real-time memory gauge and `/proc/meminfo` breakdown (Used, Available, Page Cache/Buffers, MemFree, ZRAM Swap) with automatic **3-second** non-blocking refresh.
- **Application Manager**: Lists installed third-party packages (`pm list packages -f -3`), detects running processes and active launcher/IME, supports multi-select filtering, and safely force-stops selected apps after confirmation. Critical & system packages are strictly protected.
- **Quick Optimize**:
  - Disable all three global animation scales (`window_animation_scale`, `transition_animation_scale`, `animator_duration_scale` -> `0.0`).
  - Restore default animation scales (`1.0`).
  - Safe cleanup via `pm trim-caches` and `am kill-all` with transparent, accurate explanation (force-stopping apps does not permanently increase available RAM).
- **Device Control**: Check ADB status, reconnect over Wi-Fi ADB (`adb connect <IP:PORT>`), reboot the TV Box with confirmation, and inspect the live **ADB Command Audit Log**.

## Safety Guarantees

- Zero `shell=True` subprocess calls — all ADB invocations use argument lists (`subprocess.run([...], shell=False)`).
- Strict regex validation for Android package names and ADB targets.
- Never uninstalls apps, never disables system packages, and never modifies bootloader, partitions, or firmware.
- Confirmation dialogs before state-changing operations.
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
