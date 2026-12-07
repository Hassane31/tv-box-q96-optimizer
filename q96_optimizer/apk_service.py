"""APK validation, remote installation/upgrade, and package launching over ADB."""

from __future__ import annotations

import logging
import struct
import zipfile
from dataclasses import dataclass
from pathlib import Path

from .adb_client import AdbClient, AdbError
from .validators import validate_apk_path, validate_package_name

logger = logging.getLogger(__name__)

APK_INSTALL_TIMEOUT_SEC = 120


@dataclass(slots=True)
class ApkValidationResult:
    """Validation summary for a local APK file."""

    path: Path
    filename: str
    size_bytes: int
    valid: bool
    has_manifest: bool
    has_dex: bool
    has_signature_files: bool
    message: str

    @property
    def size_human(self) -> str:
        size = float(self.size_bytes)
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024.0 or unit == "GB":
                return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
            size /= 1024.0
        return f"{self.size_bytes} B"


class ApkService:
    """Handles local APK inspection/validation, `adb install [-r]`, and app launching."""

    def __init__(self, adb: AdbClient) -> None:
        self.adb = adb

    @staticmethod
    def validate_apk(path: str | Path) -> ApkValidationResult:
        """Inspect and validate an APK ZIP archive without executing anything on the device."""
        resolved = validate_apk_path(path)
        size_bytes = resolved.stat().st_size

        try:
            with zipfile.ZipFile(resolved, "r") as zf:
                names = set(zf.namelist())
                has_manifest = "AndroidManifest.xml" in names
                has_dex = any(n.endswith(".dex") for n in names)
                has_sig = any(
                    n.startswith("META-INF/") and n.upper().endswith((".RSA", ".DSA", ".EC", ".SF"))
                    for n in names
                )
                if not has_manifest:
                    return ApkValidationResult(
                        path=resolved,
                        filename=resolved.name,
                        size_bytes=size_bytes,
                        valid=False,
                        has_manifest=False,
                        has_dex=has_dex,
                        has_signature_files=has_sig,
                        message="Invalid APK: missing AndroidManifest.xml.",
                    )

                # Verify AndroidManifest.xml starts with Android binary XML (AXML) magic 0x00080003
                # or standard XML '<' if uncompressed text (rare, e.g. malformed).
                with zf.open("AndroidManifest.xml", "r") as mf:
                    header = mf.read(4)
                if len(header) < 4:
                    return ApkValidationResult(
                        path=resolved,
                        filename=resolved.name,
                        size_bytes=size_bytes,
                        valid=False,
                        has_manifest=True,
                        has_dex=has_dex,
                        has_signature_files=has_sig,
                        message="Invalid APK: truncated AndroidManifest.xml.",
                    )
                magic_le = struct.unpack("<H", header[:2])[0]
                if magic_le not in (0x0003,):  # RES_XML_TYPE = 0x0003
                    return ApkValidationResult(
                        path=resolved,
                        filename=resolved.name,
                        size_bytes=size_bytes,
                        valid=False,
                        has_manifest=True,
                        has_dex=has_dex,
                        has_signature_files=has_sig,
                        message="Invalid APK: AndroidManifest.xml is not valid Android binary XML.",
                    )
        except zipfile.BadZipFile:
            return ApkValidationResult(
                path=resolved,
                filename=resolved.name,
                size_bytes=size_bytes,
                valid=False,
                has_manifest=False,
                has_dex=False,
                has_signature_files=False,
                message="Corrupted file: not a valid ZIP/APK archive.",
            )
        except OSError as exc:
            return ApkValidationResult(
                path=resolved,
                filename=resolved.name,
                size_bytes=size_bytes,
                valid=False,
                has_manifest=False,
                has_dex=False,
                has_signature_files=False,
                message=f"Unable to read APK: {exc}",
            )

        sig_note = "signed (v1 META-INF)" if has_sig else "v2/unsigned check delegated to Android"
        dex_note = "contains DEX bytecode" if has_dex else "resource-only/split APK"
        return ApkValidationResult(
            path=resolved,
            filename=resolved.name,
            size_bytes=size_bytes,
            valid=True,
            has_manifest=True,
            has_dex=has_dex,
            has_signature_files=has_sig,
            message=f"Valid APK archive ({dex_note}; {sig_note}).",
        )

    def install_apk(
        self,
        serial: str,
        apk_path: str | Path,
        *,
        replace_existing: bool = False,
    ) -> tuple[bool, str]:
        """Install or update an APK via `adb install [-r] <apk_path>`."""
        validation = self.validate_apk(apk_path)
        if not validation.valid:
            return False, validation.message

        args = ["install"]
        if replace_existing:
            args.append("-r")
        args.append(str(validation.path))

        res = self.adb.run(args, serial=serial, timeout=APK_INSTALL_TIMEOUT_SEC, check=False)
        output = "\n".join(part for part in (res.stdout.strip(), res.stderr.strip()) if part).strip()
        success = res.returncode == 0 and "success" in output.lower()
        return success, output or f"ADB exited with code {res.returncode}"

    def launch_app(self, serial: str, package_name: str) -> tuple[bool, str]:
        """Launch an installed Android app using `monkey` (tries LAUNCHER then LEANBACK_LAUNCHER)."""
        pkg = validate_package_name(package_name)
        categories = (
            "android.intent.category.LAUNCHER",
            "android.intent.category.LEANBACK_LAUNCHER",
        )
        last_output = ""
        for category in categories:
            try:
                res = self.adb.run(
                    ["shell", "monkey", "-p", pkg, "-c", category, "1"],
                    serial=serial,
                    timeout=10,
                    check=False,
                )
            except AdbError as exc:
                return False, str(exc)

            combined = "\n".join(
                part for part in (res.stdout.strip(), res.stderr.strip()) if part
            ).strip()
            last_output = combined
            if res.returncode == 0 and "events injected: 1" in combined.lower():
                return True, f"Launched {pkg} ({category.rsplit('.', 1)[-1]}).\n{combined}"

        return False, last_output or f"Unable to launch {pkg}: no launchable activity found."
