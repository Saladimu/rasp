import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from datetime import datetime, timezone
from typing import Any

from .config import settings

_CACHE: dict[str, Any] = {"data": None, "ts": 0.0}
_CACHE_TTL = 5.0
_USB_CACHE: dict[str, Any] = {"data": None, "ts": 0.0}
_USB_CACHE_TTL = 5.0
_HIDDEN_MOUNTS: dict[str, float] = {}
_HIDDEN_TTL = 45.0
_cpu_model_cache: str | None = None
_cpu_sample_lock = threading.Lock()
_cpu_last_percent: float | None = None
_cpu_last_sample_at = 0.0
_CPU_SAMPLE_SECONDS = 0.1
_CPU_MIN_REUSE_SECONDS = 1.0


def _sample_cpu_percent() -> float | None:
    """Take a real CPU sample and avoid back-to-back zero-delta readings."""
    global _cpu_last_percent, _cpu_last_sample_at
    try:
        import psutil
    except Exception:
        return None
    with _cpu_sample_lock:
        now = time.monotonic()
        if (
            _cpu_last_percent is not None
            and now - _cpu_last_sample_at < _CPU_MIN_REUSE_SECONDS
        ):
            return _cpu_last_percent
        try:
            sample = float(psutil.cpu_percent(interval=_CPU_SAMPLE_SECONDS))
        except Exception:
            return _cpu_last_percent
        _cpu_last_percent = sample
        _cpu_last_sample_at = now
        return sample


def format_bytes(value: int) -> str:
    gb = value / (1024 ** 3)
    if gb >= 10:
        return f"{gb:.0f} GB"
    if gb >= 1:
        return f"{gb:.1f} GB"
    mb = value / (1024 ** 2)
    if mb >= 1:
        return f"{mb:.0f} MB"
    return f"{value} B"


def format_gb(value: int) -> str:
    gb = max(value, 0) / (1024 ** 3)
    if gb >= 10:
        return f"{gb:.1f} GB"
    return f"{gb:.2f} GB"


def cpu_model_name() -> str:
    global _cpu_model_cache
    if _cpu_model_cache:
        return _cpu_model_cache
    model = ""
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as handle:
            for line in handle:
                if line.lower().startswith("model name") or line.lower().startswith("hardware"):
                    model = line.split(":", 1)[1].strip()
                    if model:
                        break
    except OSError:
        model = ""
    if not model:
        try:
            import platform

            model = (platform.processor() or platform.machine() or "").strip()
        except Exception:
            model = ""
    _cpu_model_cache = model or "Not Available"
    return _cpu_model_cache


_THROTTLE_HISTORY: list[int] = []
_THROTTLE_HISTORY_MAX = 8
_ACTIVE_UNDERVOLTAGE = 1 << 0
_ACTIVE_FREQ_CAP = 1 << 1
_ACTIVE_THROTTLED = 1 << 2
_ACTIVE_SOFT_TEMP = 1 << 3
_ACTIVE_MASK = 0xF
_HISTORICAL_UNDERVOLTAGE = 1 << 16
_POWER_ADVICE = "Use a dedicated 5V/3A adapter and a short, thick USB cable"
_POWER_VOLTAGE_LOW = 4.75
_POWER_VOLTAGE_HIGH = 5.25

_THROTTLE_FLAGS = (
    (_ACTIVE_UNDERVOLTAGE, "under-voltage"),
    (_ACTIVE_FREQ_CAP, "freq capped"),
    (_ACTIVE_THROTTLED, "throttled"),
    (_ACTIVE_SOFT_TEMP, "soft temp limit"),
    (_HISTORICAL_UNDERVOLTAGE, "under-voltage occurred"),
    (1 << 17, "freq cap occurred"),
    (1 << 18, "throttling occurred"),
    (1 << 19, "soft temp limit occurred"),
)


def _parse_vcgencmd_temp(output: str) -> str | None:
    text = (output or "").strip()
    if not text:
        return None
    match = re.search(r"temp\s*=\s*(-?\d+(?:\.\d+)?)", text, re.IGNORECASE)
    if not match:
        match = re.search(r"(-?\d+(?:\.\d+)?)", text)
    if not match:
        return None
    try:
        return f"{float(match.group(1)):.1f}°C"
    except ValueError:
        return None


def _parse_vcgencmd_throttled(output: str) -> int | None:
    text = (output or "").strip()
    if not text:
        return None
    match = re.search(r"throttled\s*=\s*(0x[0-9a-fA-F]+|\d+)", text, re.IGNORECASE)
    if not match:
        return None
    try:
        return int(match.group(1), 0)
    except ValueError:
        return None


def _run_process(args: list[str]) -> str | None:
    try:
        completed = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    text = f"{completed.stdout or ''}\n{completed.stderr or ''}".strip()
    return text or None


def _decode_sys_text(raw: bytes | str, collapse: bool = True) -> str:
    if isinstance(raw, bytes):
        text = raw.split(b"\x00", 1)[0].decode("utf-8", "replace")
    else:
        text = str(raw).split("\x00", 1)[0]
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if collapse:
        return " ".join(text.split()).strip()
    return text.strip()


def _read_file_safe(path: str, collapse: bool = True) -> str | None:
    try:
        with open(path, "rb") as handle:
            text = _decode_sys_text(handle.read(), collapse=collapse)
    except OSError:
        return None
    return text or None


def _host_file_candidates(path: str) -> list[str]:
    host_path = f"/proc/1/root{path}"
    candidates = [host_path, path]
    seen: list[str] = []
    for item in candidates:
        if item not in seen:
            seen.append(item)
    return seen


def _read_host_file(path: str, collapse: bool = True) -> str | None:
    for candidate in _host_file_candidates(path):
        text = _read_file_safe(candidate, collapse=collapse)
        if text:
            return text
    nsenter = shutil.which("nsenter")
    if nsenter and os.path.exists("/proc/1/ns/mnt"):
        try:
            completed = subprocess.run(
                [nsenter, "-t", "1", "-m", "--", "cat", path],
                capture_output=True,
                timeout=3,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            completed = None
        if completed is not None:
            text = _decode_sys_text(completed.stdout or b"", collapse=collapse)
            if text:
                return text
    return None


def _cpuinfo_field(text: str, *names: str) -> str | None:
    wanted = {name.lower() for name in names}
    for line in (text or "").splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        if key.strip().lower() in wanted:
            value = value.strip()
            if value:
                return value
    return None


def _cpuinfo_model() -> str | None:
    text = _read_host_file("/proc/cpuinfo", collapse=False)
    if not text:
        return None
    model = _cpuinfo_field(text, "Model")
    if model and not model.isdigit() and len(model) > 3:
        return model
    hardware = _cpuinfo_field(text, "Hardware")
    if hardware and not hardware.isdigit():
        return hardware
    model_name = _cpuinfo_field(text, "model name")
    if model_name:
        return model_name
    return None


def _usable_model(value: str | None) -> str | None:
    text = (value or "").strip()
    if not text:
        return None
    lowered = text.lower()
    if lowered in {"none", "not available", "default string", "system product name", "to be filled by o.e.m."}:
        return None
    return text


def _device_model_name() -> str:
    for path in (
        "/proc/device-tree/model",
        "/sys/firmware/devicetree/base/model",
        "/sys/devices/virtual/dmi/id/product_name",
        "/sys/class/dmi/id/product_name",
    ):
        value = _usable_model(_read_host_file(path))
        if value:
            return value
    value = _usable_model(_cpuinfo_model())
    if value:
        return value
    compatible = _read_host_file("/proc/device-tree/compatible") or _read_host_file(
        "/sys/firmware/devicetree/base/compatible"
    )
    if compatible:
        first = compatible.split(",")[0].strip()
        if _usable_model(first):
            return first
    try:
        import platform

        value = _usable_model(platform.machine())
        if value:
            return value
    except Exception:
        pass
    return "Not Available"


def _parse_os_release(text: str) -> str | None:
    fields: dict[str, str] = {}
    for line in (text or "").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, raw = stripped.split("=", 1)
        fields[key] = raw.strip().strip('"').strip("'")
    pretty = fields.get("PRETTY_NAME") or fields.get("NAME")
    version = fields.get("VERSION_ID") or fields.get("VERSION")
    if pretty:
        return pretty
    if fields.get("NAME") and version:
        return f"{fields['NAME']} {version}"
    return version or None


def _os_pretty_name() -> str:
    for path in ("/etc/os-release", "/usr/lib/os-release"):
        value = _parse_os_release(_read_host_file(path, collapse=False) or "")
        if value:
            return value
    try:
        import platform

        system = (platform.system() or "").strip()
        release = (platform.release() or "").strip()
        if system and release:
            return f"{system} {release}"
        if system:
            return system
    except Exception:
        pass
    return "Not Available"


def _kernel_arch() -> str:
    try:
        info = os.uname()
        release = (info.release or "").strip()
        machine = (info.machine or "").strip()
        if release and machine:
            return f"{release} {machine}"
        if release or machine:
            return release or machine
    except OSError:
        pass
    for args in (["uname", "-rm"], ["uname", "-r"]):
        value = _decode_sys_text(_run_process(args) or "")
        if value:
            return value
    nsenter = shutil.which("nsenter")
    if nsenter and os.path.exists("/proc/1/ns/uts"):
        value = _decode_sys_text(_run_process([nsenter, "-t", "1", "-u", "--", "uname", "-rm"]) or "")
        if value:
            return value
    text = _read_host_file("/proc/version", collapse=False)
    if text:
        parts = text.split()
        if len(parts) >= 3:
            machine = ""
            try:
                machine = os.uname().machine
            except OSError:
                machine = ""
            return f"{parts[2]} {machine}".strip()
        return text.split("\n", 1)[0]
    return "Not Available"


def collect_system_info() -> dict[str, str]:
    device_model = "Not Available"
    os_pretty_name = "Not Available"
    kernel_arch = "Not Available"
    try:
        device_model = _device_model_name()
    except Exception:
        pass
    try:
        os_pretty_name = _os_pretty_name()
    except Exception:
        pass
    try:
        kernel_arch = _kernel_arch()
    except Exception:
        pass
    return {
        "device_model": device_model or "Not Available",
        "os_pretty_name": os_pretty_name or "Not Available",
        "kernel_arch": kernel_arch or "Not Available",
    }


def _vcgencmd_binaries() -> list[str]:
    found: list[str] = []
    env_path = os.environ.get("VCGENCMD_PATH", "").strip()
    if env_path:
        found.append(env_path)
    which = shutil.which("vcgencmd")
    if which:
        found.append(which)
    found.extend(
        [
            "/usr/bin/vcgencmd",
            "/opt/vc/bin/vcgencmd",
            "/usr/local/bin/vcgencmd",
            "/proc/1/root/usr/bin/vcgencmd",
            "/proc/1/root/opt/vc/bin/vcgencmd",
        ]
    )
    binaries: list[str] = []
    seen: set[str] = set()
    for path in found:
        if path in seen:
            continue
        seen.add(path)
        if os.path.isfile(path) and os.access(path, os.X_OK):
            binaries.append(path)
    return binaries


def _vcgencmd_outputs(extra: list[str]):
    nsenter = shutil.which("nsenter")
    for binary in _vcgencmd_binaries():
        text = _run_process([binary, *extra])
        if text:
            yield text
    if nsenter and os.path.exists("/proc/1/ns/mnt"):
        text = _run_process([nsenter, "-t", "1", "-m", "--", "vcgencmd", *extra])
        if text:
            yield text


def _first_vcgencmd(extra: list[str], parser):
    for text in _vcgencmd_outputs(extra):
        value = parser(text)
        if value is not None:
            return value
    return None


def _vcgencmd_temperature() -> tuple[str, str] | None:
    probes = (
        (["measure_temp", "pmic"], "PMIC"),
        (["measure_temp"], "SoC"),
    )
    for extra, label in probes:
        value = _first_vcgencmd(extra, _parse_vcgencmd_temp)
        if value:
            return value, label
    return None


def _sysfs_temperature() -> tuple[str, str] | None:
    base = "/sys/class/thermal"
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return None
    zones: list[tuple[float, str]] = []
    for name in names:
        if not name.startswith("thermal_zone"):
            continue
        zone = os.path.join(base, name)
        try:
            with open(os.path.join(zone, "temp"), encoding="utf-8") as handle:
                celsius = int(handle.read().strip()) / 1000.0
            kind = "SoC"
            try:
                with open(os.path.join(zone, "type"), encoding="utf-8") as handle:
                    kind = handle.read().strip() or "SoC"
            except OSError:
                pass
            zones.append((celsius, kind))
        except (OSError, ValueError):
            continue
    if not zones:
        return None
    chosen = zones[0]
    for celsius, kind in zones:
        lowered = kind.lower()
        if "pmic" in lowered:
            chosen = (celsius, kind)
            break
        if "cpu" in lowered or "soc" in lowered:
            chosen = (celsius, kind)
    celsius, kind = chosen
    label = "PMIC" if "pmic" in kind.lower() else "SoC"
    return f"{celsius:.1f}°C", label


def read_pmic_temperature() -> tuple[str, str]:
    value = _vcgencmd_temperature()
    if value:
        return value
    value = _sysfs_temperature()
    if value:
        return value
    return "Not Available", ""


def _throttle_hex(value: int) -> str:
    return f"0x{value:x}"


def _flag_labels(value: int) -> list[str]:
    return [label for bit, label in _THROTTLE_FLAGS if value & bit]


def _record_throttle(value: int) -> list[int]:
    _THROTTLE_HISTORY.append(value)
    if len(_THROTTLE_HISTORY) > _THROTTLE_HISTORY_MAX:
        del _THROTTLE_HISTORY[0 : len(_THROTTLE_HISTORY) - _THROTTLE_HISTORY_MAX]
    return list(_THROTTLE_HISTORY)


def _parse_pmic_adc_voltage(output: str, rail: str = "EXT5V_V") -> float | None:
    pattern = rf"^\s*{re.escape(rail)}\s+volt\(\d+\)\s*=\s*(-?\d+(?:\.\d+)?)\s*V"
    match = re.search(pattern, output or "", re.IGNORECASE | re.MULTILINE)
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def _hwmon_input_voltage() -> float | None:
    base = "/sys/class/hwmon"
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return None
    candidates: list[float] = []
    for name in names:
        directory = os.path.join(base, name)
        try:
            files = os.listdir(directory)
        except OSError:
            continue
        for filename in files:
            if not re.fullmatch(r"in\d+_input", filename):
                continue
            try:
                with open(os.path.join(directory, filename), encoding="utf-8") as handle:
                    millivolts = int(handle.read().strip())
            except (OSError, ValueError):
                continue
            volts = millivolts / 1000.0
            if 4.0 <= volts <= 6.0:
                candidates.append(volts)
    return max(candidates) if candidates else None


def read_power_voltage() -> float | None:
    for args in (["pmic_read_adc", "EXT5V_V"], ["pmic_read_adc"]):
        value = _first_vcgencmd(args, _parse_pmic_adc_voltage)
        # A 0 V reading usually means the rail is not populated, not a live 5V input.
        if value is not None and 3.0 <= value <= 6.0:
            return value
    return _hwmon_input_voltage()


def _voltage_state(value: float | None) -> str:
    if value is None:
        return "unknown"
    if value < _POWER_VOLTAGE_LOW:
        return "low"
    if value > _POWER_VOLTAGE_HIGH:
        return "high"
    return "normal"


def _voltage_alert(value: float | None) -> tuple[str, str]:
    state = _voltage_state(value)
    if state == "low":
        return state, f"Low voltage: {value:.2f} V"
    if state == "high":
        return state, f"High voltage: {value:.2f} V"
    return state, ""


def _power_report(value: int | None, history: list[int], voltage: float | None) -> dict[str, Any]:
    voltage_state, voltage_alert = _voltage_alert(voltage)
    voltage_text = f"{voltage:.2f} V" if voltage is not None else "Not Available"
    raw = f"throttled={_throttle_hex(value)}" if value is not None else ""

    voltage_detail = ""
    if voltage_state == "low":
        voltage_detail = (
            f"Input voltage {voltage:.2f} V is below {_POWER_VOLTAGE_LOW:.2f} V. "
            f"{_POWER_ADVICE}"
        )
    elif voltage_state == "high":
        voltage_detail = (
            f"Input voltage {voltage:.2f} V is above {_POWER_VOLTAGE_HIGH:.2f} V. "
            "Check the power adapter and USB cable before it damages the board."
        )

    if value is None:
        status = "Not Available"
        detail = "vcgencmd get_throttled is unavailable"
        if voltage_state in ("low", "high"):
            status = "Low Voltage" if voltage_state == "low" else "High Voltage"
            detail = voltage_detail
        alert = voltage_alert
    elif voltage_state in ("low", "high"):
        status = "Low Voltage" if voltage_state == "low" else "High Voltage"
        detail = voltage_detail
        alert = voltage_alert
    elif value == 0:
        status = "Clean Power Delivery"
        detail = "Active and historical throttle flags are cleared across consecutive checks"
        if len(history) <= 1:
            detail = "Active and historical throttle flags are clear"
        alert = ""
    elif value & _ACTIVE_MASK:
        labels = _flag_labels(value & _ACTIVE_MASK)
        detail = ", ".join(labels) if labels else "Power bottleneck is active"
        if value & (_ACTIVE_UNDERVOLTAGE | _ACTIVE_THROTTLED):
            detail = f"{detail}. {_POWER_ADVICE}"
        status = "Power Issue"
        alert = "Low voltage detected by firmware" if value & _ACTIVE_UNDERVOLTAGE else ""
    elif value & _HISTORICAL_UNDERVOLTAGE:
        status = "Past Undervoltage"
        detail = f"Active flags cleared; historical under-voltage remains until reboot. {_POWER_ADVICE}"
        alert = "Low voltage occurred earlier"
    else:
        labels = _flag_labels(value)
        detail = ", ".join(labels) if labels else "Historical throttle flags remain until reboot"
        status = "Past Throttle"
        alert = ""

    return {
        "status": status,
        "raw": raw,
        "detail": detail,
        "voltage": voltage_text,
        "voltage_v": round(voltage, 2) if voltage is not None else None,
        "voltage_state": voltage_state,
        "alert": alert,
    }


_POWER_WARNING_KEY = "power_last_warning"
_POWER_WARNING_STATE_KEY = "power_warning_active"
_POWER_WARNING_STATUSES = {
    "Low Voltage",
    "High Voltage",
    "Power Issue",
    "Past Undervoltage",
    "Past Throttle",
}


def _power_warning_state() -> tuple[str, bool]:
    from .database import db_session

    try:
        with db_session() as conn:
            rows = conn.execute(
                "SELECT key, value FROM settings WHERE key IN (?, ?)",
                (_POWER_WARNING_KEY, _POWER_WARNING_STATE_KEY),
            ).fetchall()
    except Exception:
        return "", False
    stored = {row["key"]: row["value"] for row in rows}
    return stored.get(_POWER_WARNING_KEY) or "", stored.get(_POWER_WARNING_STATE_KEY) == "1"


def _update_power_warning(status: str) -> str:
    """Keep the first-seen time of the current power-warning episode."""
    stamp, active = _power_warning_state()
    warning = status in _POWER_WARNING_STATUSES
    if warning == active:
        return stamp
    try:
        if warning:
            stamp = _record_activity(_POWER_WARNING_KEY)
            _store_setting(_POWER_WARNING_STATE_KEY, "1")
        else:
            _store_setting(_POWER_WARNING_STATE_KEY, "0")
    except Exception:
        return stamp
    return stamp


def read_power_delivery() -> dict[str, Any]:
    value = _first_vcgencmd(["get_throttled"], _parse_vcgencmd_throttled)
    voltage = read_power_voltage()
    if value is None:
        report = _power_report(None, [], voltage)
    else:
        report = _power_report(value, _record_throttle(value), voltage)
    report["last_warning"] = _update_power_warning(report["status"])
    return report


def _read_meminfo_swap(path: str) -> tuple[int, int] | None:
    try:
        values: dict[str, int] = {}
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("SwapTotal:") or line.startswith("SwapFree:"):
                    key, raw, *_rest = line.split()
                    values[key.rstrip(":")] = int(raw) * 1024
        total = values.get("SwapTotal")
        free = values.get("SwapFree")
        if total is None or free is None:
            return None
        return total, max(total - free, 0)
    except (OSError, ValueError):
        return None


def _swap_usage() -> tuple[int, int] | None:
    try:
        import psutil

        stat = psutil.swap_memory()
        if stat.total:
            return int(stat.total), int(stat.used)
    except Exception:
        pass
    for path in ("/proc/meminfo", "/proc/1/root/proc/meminfo"):
        parsed = _read_meminfo_swap(path)
        if parsed and parsed[0]:
            return parsed
    return None


_SKIP_FS = {
    "proc",
    "sysfs",
    "cgroup",
    "cgroup2",
    "tmpfs",
    "devtmpfs",
    "devpts",
    "overlay",
    "squashfs",
    "autofs",
    "fuse.portal",
    "fusectl",
    "rpc_pipefs",
    "securityfs",
    "pstore",
    "bpf",
    "tracefs",
    "debugfs",
    "configfs",
    "hugetlbfs",
    "mqueue",
    "binfmt_misc",
    "nsfs",
    "ramfs",
    "iso9660",
}

_SKIP_MOUNT_PREFIXES = (
    "/proc",
    "/sys",
    "/dev",
    "/run/docker",
    "/var/lib/docker",
    "/var/lib/containerd",
    "/boot",
    "/snap",
)


def _host_command(args: list[str]) -> str | None:
    nsenter = shutil.which("nsenter")
    if nsenter and os.path.exists("/proc/1/ns/mnt"):
        text = _run_process([nsenter, "-t", "1", "-m", "--", *args])
        if text:
            return text
    return _run_process(args)


def _host_stdout(args: list[str], timeout: int = 3) -> str | None:
    nsenter = shutil.which("nsenter")
    commands: list[list[str]] = []
    if nsenter and os.path.exists("/proc/1/ns/mnt"):
        commands.append([nsenter, "-t", "1", "-m", "-u", "-i", "-n", "--", *args])
        commands.append([nsenter, "-t", "1", "-m", "--", *args])
    commands.append(args)
    for command in commands:
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        text = (completed.stdout or "").strip()
        if completed.returncode == 0 and text:
            return text
    return None

_BT_CACHE: dict[str, Any] = {"data": None, "ts": 0.0}
_BT_CACHE_TTL = 5.0
_BT_UNAVAILABLE_MESSAGE = "Bluetooth is not available on this host."
_BT_ADAPTER = "hci0"
_PI_RUNTIME_DIR = "/run/user/1000"
_PI_DBUS_ADDRESS = f"unix:path={_PI_RUNTIME_DIR}/bus"


def _host_shell_result(script: str, timeout: int = 15):
    nsenter = shutil.which("nsenter")
    commands: list[list[str]] = []
    if nsenter and os.path.exists("/proc/1/ns/mnt"):
        commands.append([nsenter, "-t", "1", "-m", "-u", "-i", "-n", "sh", "-c", script])
    commands.append(["sh", "-c", script])
    last = None
    for command in commands:
        try:
            last = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            last = None
            continue
        if last.returncode == 0:
            return last
    return last


def _pi_obex_service(action: str) -> None:
    direct = (
        f"runuser -u pi -- env XDG_RUNTIME_DIR={_PI_RUNTIME_DIR} "
        f"DBUS_SESSION_BUS_ADDRESS={_PI_DBUS_ADDRESS} systemctl --user {action} obex.service"
    )
    fallback = (
        f"su - pi -c 'XDG_RUNTIME_DIR={_PI_RUNTIME_DIR} "
        f"DBUS_SESSION_BUS_ADDRESS={_PI_DBUS_ADDRESS} systemctl --user {action} obex.service'"
    )
    _host_shell_result(f"{direct} 2>/dev/null || {fallback} 2>/dev/null || true", timeout=20)


def _prepare_bluetooth_stack() -> None:
    _host_shell_result("rfkill unblock bluetooth 2>/dev/null || true", timeout=10)
    _host_shell_result(
        "systemctl start bluetooth 2>/dev/null || service bluetooth start 2>/dev/null || true",
        timeout=20,
    )
    _host_shell_result("chmod 777 /var/run/sdp 2>/dev/null || true", timeout=5)
    _host_shell_result(f"hciconfig {_BT_ADAPTER} up 2>/dev/null || true", timeout=10)
    _host_shell_result(
        "if ! sdptool browse local 2>/dev/null | grep -qi OPUSH; then "
        "sdptool add --channel=9 OPUSH 2>/dev/null || true; fi",
        timeout=15,
    )
    _pi_obex_service("restart")


def _host_command_result(args: list[str], timeout: int = 8):
    nsenter = shutil.which("nsenter")
    commands: list[list[str]] = []
    if nsenter and os.path.exists("/proc/1/ns/mnt"):
        commands.append([nsenter, "-t", "1", "-m", "--", *args])
    commands.append(args)
    last = None
    for command in commands:
        try:
            last = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            last = None
            continue
        if last.returncode == 0:
            return last
    return last


def _parse_bluetooth_show(text: str) -> dict[str, Any]:
    adapter = ""
    name = ""
    powered = False
    for line in (text or "").splitlines():
        stripped = line.strip()
        match = re.match(r"Controller\s+([0-9A-Fa-f:]{17})\s*(.*)", stripped)
        if match:
            adapter = match.group(1)
            rest = match.group(2).strip()
            if rest and not rest.startswith("("):
                name = rest
            continue
        lower = stripped.lower()
        if lower.startswith("powered:"):
            powered = stripped.split(":", 1)[1].strip().lower() == "yes"
        elif lower.startswith("powerstate:"):
            powered = stripped.split(":", 1)[1].strip().lower() == "on"
        elif lower.startswith("alias:") and not name:
            name = stripped.split(":", 1)[1].strip()
    return {"adapter": adapter, "name": name, "powered": powered}


def _parse_bluetooth_devices(text: str) -> list[dict[str, Any]]:
    devices: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line in (text or "").splitlines():
        match = re.match(r"Device\s+([0-9A-Fa-f:]{17})\s*(.*)", line.strip())
        if not match:
            continue
        mac = match.group(1).upper()
        if mac in seen:
            continue
        seen.add(mac)
        devices.append({"mac": mac, "name": match.group(2).strip() or mac})
    return devices


def _collect_connected_bluetooth_devices() -> list[dict[str, Any]]:
    devices = _parse_bluetooth_devices(_host_command(["bluetoothctl", "devices", "Connected"]) or "")
    if devices:
        return devices
    for device in _parse_bluetooth_devices(_host_command(["bluetoothctl", "devices"]) or "")[:8]:
        info = _host_command(["bluetoothctl", "info", device["mac"]]) or ""
        if re.search(r"^\s*Connected:\s*yes\s*$", info, re.IGNORECASE | re.MULTILINE):
            devices.append(device)
    return devices


def collect_bluetooth() -> dict[str, Any]:
    now = time.monotonic()
    cached = _BT_CACHE["data"]
    if cached and now - _BT_CACHE["ts"] < _BT_CACHE_TTL:
        return dict(cached)

    info: dict[str, Any] = {
        "available": False,
        "powered": False,
        "adapter": "",
        "name": "",
        "devices": [],
        "message": _BT_UNAVAILABLE_MESSAGE,
    }
    show = _host_command(["bluetoothctl", "show"]) or _host_command(["bluetoothctl", "list"])
    if show:
        parsed = _parse_bluetooth_show(show)
        info.update(parsed)
        info["available"] = bool(parsed["adapter"])
        if info["available"]:
            info["message"] = ""
            if parsed["powered"]:
                info["devices"] = _collect_connected_bluetooth_devices()
        else:
            info["message"] = "No Bluetooth adapter found."
    _BT_CACHE["data"] = info
    _BT_CACHE["ts"] = now
    return dict(info)


def _bluetoothctl_feature(feature: str, action: str) -> tuple[bool, str]:
    result = _host_command_result(["bluetoothctl", feature, action], timeout=10)
    if result is None:
        return False, _BT_UNAVAILABLE_MESSAGE
    output = f"{result.stdout or ''}\n{result.stderr or ''}".strip()
    if result.returncode != 0:
        return False, output or f"bluetoothctl {feature} {action} failed."
    return True, output


def _reset_bluetooth_cache() -> None:
    _BT_CACHE["data"] = None
    _BT_CACHE["ts"] = 0.0


def set_bluetooth_power(enabled: bool) -> tuple[bool, str]:
    _reset_bluetooth_cache()

    if enabled:
        _prepare_bluetooth_stack()
        for feature in ("power", "pairable", "discoverable"):
            ok, output = _bluetoothctl_feature(feature, "on")
            if not ok:
                return False, output
    else:
        _pi_obex_service("stop")
        for feature in ("discoverable", "pairable", "power"):
            ok, output = _bluetoothctl_feature(feature, "off")
            if not ok:
                return False, output
        _host_shell_result(f"hciconfig {_BT_ADAPTER} down 2>/dev/null || true", timeout=10)
        _host_shell_result("rfkill block bluetooth 2>/dev/null || true", timeout=10)

    _reset_bluetooth_cache()
    state = collect_bluetooth()
    if enabled:
        if not state["available"]:
            return False, state["message"] or _BT_UNAVAILABLE_MESSAGE
        if not state["powered"]:
            return False, "Bluetooth power change was not applied."
    elif state["available"] and state["powered"]:
        return False, "Bluetooth power change was not applied."

    record_bluetooth_activity()
    return True, f"Bluetooth turned {'on' if enabled else 'off'}."


_WIFI_CACHE: dict[str, Any] = {"data": None, "ts": 0.0}
_WIFI_CACHE_TTL = 5.0
_WIFI_LAST_GOOD: dict[str, Any] = {"data": None, "ts": 0.0}
_WIFI_LAST_GOOD_TTL = 120.0
_WIFI_LAST_CONNECTED: dict[str, Any] = {"data": None, "ts": 0.0}
_WIFI_LAST_CONNECTED_TTL = 90.0
_WIFI_UNAVAILABLE_MESSAGE = "Wi-Fi is not available on this host."


def _parse_nmcli_wifi_device(text: str) -> dict[str, str] | None:
    for line in (text or "").splitlines():
        parts = line.split(":")
        if len(parts) < 3:
            continue
        device, kind, state = parts[0].strip(), parts[1].strip(), parts[2].strip()
        connection = ":".join(parts[3:]).strip()
        if kind == "wifi":
            return {"interface": device, "state": state, "connection": connection}
    return None


def _wifi_interface() -> str:
    text = _host_command(["iw", "dev"]) or ""
    match = re.search(r"^\s*Interface\s+(\S+)", text, re.MULTILINE)
    if match:
        return match.group(1)
    text = _host_command(["ip", "-brief", "link", "show"]) or ""
    for line in text.splitlines():
        name = line.split()[0] if line.split() else ""
        if name.startswith(("wlan", "wlp", "wl")):
            return name
    return ""


def _wifi_radio_state(interface: str) -> tuple[bool, str]:
    result = _host_command_result(["nmcli", "radio", "wifi"], timeout=5)
    if result is not None and result.returncode == 0:
        text = (result.stdout or "").strip().lower()
        if text in {"enabled", "disabled"}:
            return text == "enabled", "nmcli"
    text = _host_command(["rfkill", "list", "wifi"]) or ""
    if text:
        soft = re.search(r"Soft blocked:\s*(yes|no)", text, re.IGNORECASE)
        hard = re.search(r"Hard blocked:\s*(yes|no)", text, re.IGNORECASE)
        blocked = (soft and soft.group(1).lower() == "yes") or (
            hard and hard.group(1).lower() == "yes"
        )
        return not blocked, "rfkill"
    text = _host_command(["ip", "-brief", "link", "show", interface]) or ""
    if text:
        flags = text.split("<", 1)[1].split(">", 1)[0] if "<" in text else text
        return "UP" in flags, ""
    return False, ""


def _wifi_ip_address(interface: str) -> str:
    # nmcli can report the address through NetworkManager even when the
    # container is not in the host network namespace.
    text = (
        _host_stdout(
            ["nmcli", "-t", "-f", "IP4.ADDRESS", "device", "show", interface],
            timeout=5,
        )
        or ""
    )
    match = re.search(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", text)
    if match:
        return match.group(1)
    # ip needs the host network namespace, unlike the mount-only nsenter used
    # by _host_command.
    text = (
        _host_stdout(
            ["ip", "-4", "-brief", "addr", "show", "dev", interface],
            timeout=5,
        )
        or ""
    )
    match = re.search(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", text)
    return match.group(1) if match else ""


def _wifi_device_details(interface: str) -> dict[str, str]:
    details = {"state": "", "connection": "", "ip": ""}
    text = (
        _host_stdout(
            [
                "nmcli",
                "-t",
                "-f",
                "GENERAL.STATE,GENERAL.CONNECTION,IP4.ADDRESS",
                "device",
                "show",
                interface,
            ],
            timeout=5,
        )
        or ""
    )
    for line in text.splitlines():
        fields = _split_nmcli_fields(line)
        if len(fields) < 2:
            continue
        key = fields[0].strip()
        value = ":".join(fields[1:]).strip()
        if key.startswith("GENERAL.STATE"):
            details["state"] = value
        elif key.startswith("GENERAL.CONNECTION"):
            details["connection"] = "" if value in {"", "--"} else value
        elif key.startswith("IP4.ADDRESS"):
            match = re.search(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", value)
            if match and not details["ip"]:
                details["ip"] = match.group(1)
    return details


def _wifi_connection_info(interface: str) -> dict[str, str]:
    info = {"ssid": "", "signal": "", "ip": "", "connection": "", "_state": "unknown"}
    details = _wifi_device_details(interface)
    info["connection"] = details["connection"]
    if details["state"]:
        connected = details["state"].startswith("100") or details["state"].lower() == "connected"
        info["_state"] = "connected" if connected else "disconnected"
    text = _host_stdout(["nmcli", "-t", "-f", "ACTIVE,SSID,SIGNAL", "dev", "wifi"], timeout=5) or ""
    for line in text.splitlines():
        parts = _split_nmcli_fields(line)
        if len(parts) < 3 or parts[0].strip().lower() not in {"yes", "*"}:
            continue
        ssid = ":".join(parts[1:-1]).strip()
        if ssid:
            info["ssid"] = ssid
            info["signal"] = parts[-1].strip()
            break
    if not info["ssid"] and info["_state"] == "connected" and details["connection"]:
        # The scan list can briefly omit the active AP; the connection name
        # from NetworkManager is the next best SSID source.
        info["ssid"] = details["connection"]
    if not info["ssid"]:
        text = _host_stdout(["iwgetid", "-r", interface], timeout=5) or ""
        if text:
            info["ssid"] = text.split("\n", 1)[0].strip()
    if not info["ssid"]:
        text = _host_stdout(["iw", "dev", interface, "link"], timeout=5) or ""
        match = re.search(r"^\s*SSID:\s*(.+)$", text, re.MULTILINE)
        if match:
            info["ssid"] = match.group(1).strip()
        match = re.search(r"signal:\s*(-?\d+)\s*dBm", text)
        if match and not info["signal"]:
            info["signal"] = f"{match.group(1)} dBm"
    info["ip"] = details["ip"]
    if not info["ip"]:
        text = _host_command(["ip", "-4", "-brief", "addr", "show", "dev", interface]) or ""
        match = re.search(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b", text)
        if match:
            info["ip"] = match.group(1)
    if not info["ip"]:
        info["ip"] = _wifi_ip_address(interface)
    return info


def _split_nmcli_fields(line: str) -> list[str]:
    fields: list[str] = []
    current = ""
    escaped = False
    for char in line:
        if escaped:
            current += char
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ":":
            fields.append(current)
            current = ""
        else:
            current += char
    if escaped:
        current += "\\"
    fields.append(current)
    return fields


def _wifi_saved_networks() -> list[str]:
    text = _host_command(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"]) or ""
    names: list[str] = []
    for line in text.splitlines():
        fields = _split_nmcli_fields(line)
        if len(fields) < 2 or fields[-1].strip() != "802-11-wireless":
            continue
        name = ":".join(fields[:-1]).strip()
        if name:
            names.append(name)
    return names


def _wifi_visible_networks() -> dict[str, int]:
    text = (
        _host_command(
            ["nmcli", "-t", "-f", "SSID,SIGNAL", "device", "wifi", "list", "--rescan", "no"]
        )
        or ""
    )
    visible: dict[str, int] = {}
    for line in text.splitlines():
        fields = _split_nmcli_fields(line)
        if len(fields) < 2:
            continue
        ssid = ":".join(fields[:-1]).strip()
        if not ssid:
            continue
        signal = fields[-1].strip()
        if not signal.isdigit():
            continue
        visible[ssid] = int(signal)
    return visible


def wifi_visible_networks() -> dict[str, int]:
    return _wifi_visible_networks()


def wifi_saved_networks() -> list[str]:
    return _wifi_saved_networks()


def wired_connection_active() -> bool:
    text = (
        _host_stdout(
            ["nmcli", "-t", "-f", "DEVICE,TYPE,STATE", "device", "status"],
            timeout=8,
        )
        or ""
    )
    for line in text.splitlines():
        fields = _split_nmcli_fields(line)
        if len(fields) < 3:
            continue
        kind = fields[1].strip()
        state = fields[2].strip().lower()
        if kind == "ethernet" and state.startswith("connected"):
            return True
    return False


def _wifi_networks(active_ssid: str) -> list[dict[str, Any]]:
    saved = set(_wifi_saved_networks())
    visible = _wifi_visible_networks()
    networks: dict[str, dict[str, Any]] = {}
    for ssid in saved:
        networks[ssid] = {
            "ssid": ssid,
            "signal": visible.get(ssid, 0),
            "saved": True,
            "active": bool(active_ssid) and ssid == active_ssid,
        }
    for ssid, signal in visible.items():
        if ssid in networks:
            continue
        networks[ssid] = {
            "ssid": ssid,
            "signal": signal,
            "saved": False,
            "active": bool(active_ssid) and ssid == active_ssid,
        }
    if active_ssid and active_ssid not in networks:
        networks[active_ssid] = {
            "ssid": active_ssid,
            "signal": 0,
            "saved": active_ssid in saved,
            "active": True,
        }
    return sorted(
        networks.values(),
        key=lambda item: (
            0 if item["active"] else 1 if item["saved"] else 2,
            -item["signal"],
            item["ssid"].lower(),
        ),
    )


def invalidate_wifi_cache() -> None:
    _WIFI_CACHE["data"] = None
    _WIFI_CACHE["ts"] = 0.0


def collect_wifi() -> dict[str, Any]:
    now = time.monotonic()
    cached = _WIFI_CACHE["data"]
    if cached and now - _WIFI_CACHE["ts"] < _WIFI_CACHE_TTL:
        return dict(cached)

    info: dict[str, Any] = {
        "available": False,
        "enabled": False,
        "powered": False,
        "interface": "",
        "ssid": "",
        "connection": "",
        "signal": "",
        "ip": "",
        "backend": "",
        "networks": [],
        "message": _WIFI_UNAVAILABLE_MESSAGE,
    }
    device = _parse_nmcli_wifi_device(
        _host_command(
            ["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device", "status"]
        )
        or ""
    )
    interface = device["interface"] if device else _wifi_interface()
    if interface:
        powered, backend = _wifi_radio_state(interface)
        info.update(
            {
                "available": True,
                "enabled": powered,
                "powered": powered,
                "interface": interface,
                "backend": backend,
                "message": "",
            }
        )
        if powered:
            connection = _wifi_connection_info(interface)
            info.update(
                {key: value for key, value in connection.items() if value and not key.startswith("_")}
            )
            if not info["ssid"] and device:
                device_state = (device.get("state") or "").lower()
                if device_state in {"connected", "connecting"} and device.get("connection"):
                    info["ssid"] = device["connection"]
            if not info["ssid"] and connection.get("_state") == "unknown":
                last = _WIFI_LAST_CONNECTED["data"]
                if last and now - _WIFI_LAST_CONNECTED["ts"] <= _WIFI_LAST_CONNECTED_TTL:
                    # All connection lookups failed at once; keep the last
                    # connected reading instead of showing "Not connected".
                    info["ssid"] = last.get("ssid", "")
                    info["signal"] = info["signal"] or last.get("signal", "")
                    info["ip"] = info["ip"] or last.get("ip", "")
                    info["connection"] = info["connection"] or last.get("connection", "")
        info["networks"] = _wifi_networks(info["ssid"])
    else:
        info["message"] = "No wireless interface found."
    if not info["available"]:
        last = _WIFI_LAST_GOOD["data"]
        if last and now - _WIFI_LAST_GOOD["ts"] <= _WIFI_LAST_GOOD_TTL:
            # Detection can fail briefly during a rescan; keep the last
            # readable snapshot instead of flashing an empty card.
            info = dict(last)
    else:
        _WIFI_LAST_GOOD["data"] = dict(info)
        _WIFI_LAST_GOOD["ts"] = now
        if info["powered"] and info["ssid"]:
            _WIFI_LAST_CONNECTED["data"] = dict(info)
            _WIFI_LAST_CONNECTED["ts"] = now
    _WIFI_CACHE["data"] = info
    _WIFI_CACHE["ts"] = now
    return dict(info)


def set_wifi_power(enabled: bool) -> tuple[bool, str]:
    state = collect_wifi()
    if not state["available"]:
        return False, state["message"] or _WIFI_UNAVAILABLE_MESSAGE
    if enabled:
        _host_command_result(["rfkill", "unblock", "wifi"], timeout=10)
    if state["backend"] == "nmcli":
        args = ["nmcli", "radio", "wifi", "on" if enabled else "off"]
    else:
        args = ["rfkill", "unblock" if enabled else "block", "wifi"]
    result = _host_command_result(args, timeout=10)
    invalidate_wifi_cache()
    if result is None:
        return False, _WIFI_UNAVAILABLE_MESSAGE
    output = f"{result.stdout or ''}\n{result.stderr or ''}".strip()
    if result.returncode != 0:
        return False, output or "Wi-Fi power change failed."
    fresh = collect_wifi()
    if bool(fresh["powered"]) != enabled:
        return False, output or "Wi-Fi power change was not applied."
    record_wifi_activity()
    return True, output or f"Wi-Fi turned {'on' if enabled else 'off'}."


_TAILSCALE_CACHE: dict[str, Any] = {"data": None, "ts": 0.0}
_TAILSCALE_CACHE_TTL = 5.0
_TAILSCALE_UNAVAILABLE_MESSAGE = "Tailscale is not installed on this host."
_TAILSCALE_STATE_MESSAGES = {
    "needslogin": "Tailscale needs login. Run 'tailscale up' on the host to authenticate.",
    "needsmachineauth": "This device is waiting for approval in the Tailscale admin console.",
    "stopped": "Tailscale is inactive.",
}


def _tailscale_hostname() -> str:
    return (
        settings.server_hostname.strip()
        or _read_host_file("/etc/hostname")
        or socket.gethostname()
        or "rasp"
    )


def _tailscale_peer_summary(online: int, total: int) -> str:
    if total <= 0:
        return "No peers"
    label = "peer" if total == 1 else "peers"
    return f"{online} of {total} {label} online"


def _tailscale_ipv4(ips: list[Any]) -> str:
    values = [str(ip) for ip in ips if ip]
    return next((ip for ip in values if ":" not in ip), values[0] if values else "")


def _parse_tailscale_json(text: str) -> dict[str, Any] | None:
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    self_node = data.get("Self") if isinstance(data.get("Self"), dict) else {}
    backend_state = str(data.get("BackendState") or "").strip()
    active = backend_state.lower() == "running"
    peers = data.get("Peer") or {}
    if isinstance(peers, dict):
        peer_values = [peer for peer in peers.values() if isinstance(peer, dict)]
    elif isinstance(peers, list):
        peer_values = [peer for peer in peers if isinstance(peer, dict)]
    else:
        peer_values = []
    peers_online = sum(1 for peer in peer_values if peer.get("Online"))
    hostname = str(self_node.get("HostName") or "").strip()
    if not hostname:
        dns_name = str(self_node.get("DNSName") or "").strip().rstrip(".")
        hostname = dns_name.split(".", 1)[0] if dns_name else ""
    ip = _tailscale_ipv4(self_node.get("TailscaleIPs") or [])
    message = ""
    if not active:
        message = _TAILSCALE_STATE_MESSAGES.get(
            backend_state.lower(), "Tailscale is inactive."
        )
    return {
        "active": active,
        "ip": ip,
        "hostname": hostname,
        "peers_online": peers_online,
        "peers_total": len(peer_values),
        "summary": _tailscale_peer_summary(peers_online, len(peer_values)),
        "message": message,
        "backend_state": backend_state,
    }


def _parse_tailscale_status_text(text: str, ip: str = "") -> dict[str, Any]:
    body = text or ""
    active = False
    hostname = ""
    first = re.search(r"^(\d+\.\d+\.\d+\.\d+)\s+(\S+)", body, re.MULTILINE)
    if first:
        ip = ip or first.group(1)
        hostname = first.group(2)
        active = True
    if not ip:
        fallback = re.search(r"\b(100\.\d{1,3}\.\d{1,3}\.\d{1,3})\b", body)
        ip = fallback.group(1) if fallback else ""
    lower = body.lower()
    if "tailscale is stopped" in lower or "logged out" in lower:
        active = False
    peer_lines = [
        line for line in body.splitlines()[1:]
        if re.search(r"\b100\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", line)
    ]
    peers_online = sum(1 for line in peer_lines if re.search(r"\bactive\b", line, re.IGNORECASE))
    return {
        "active": active,
        "ip": ip,
        "hostname": hostname,
        "peers_online": peers_online,
        "peers_total": len(peer_lines),
        "summary": _tailscale_peer_summary(peers_online, len(peer_lines)),
        "message": "" if active else "Tailscale is inactive.",
        "backend_state": "",
    }


def invalidate_tailscale_cache() -> None:
    _TAILSCALE_CACHE["data"] = None
    _TAILSCALE_CACHE["ts"] = 0.0


def collect_tailscale() -> dict[str, Any]:
    now = time.monotonic()
    cached = _TAILSCALE_CACHE["data"]
    if cached and now - _TAILSCALE_CACHE["ts"] < _TAILSCALE_CACHE_TTL:
        return dict(cached)

    info: dict[str, Any] = {
        "available": False,
        "active": False,
        "ip": "",
        "hostname": _tailscale_hostname(),
        "peers_online": 0,
        "peers_total": 0,
        "summary": "Unavailable",
        "message": _TAILSCALE_UNAVAILABLE_MESSAGE,
        "backend_state": "",
    }
    if _host_stdout(["tailscale", "version"], timeout=4):
        info["available"] = True
        info["message"] = ""
        status_json = _host_stdout(["tailscale", "status", "--json"], timeout=6)
        parsed = _parse_tailscale_json(status_json) if status_json else None
        if parsed:
            info.update(parsed)
        else:
            status_text = _host_stdout(["tailscale", "status"], timeout=6) or ""
            ip = _host_stdout(["tailscale", "ip", "-4"], timeout=4) or ""
            info.update(_parse_tailscale_status_text(status_text, ip))
        if not info["hostname"]:
            info["hostname"] = _tailscale_hostname()
        if not info["active"] and not info["message"]:
            info["message"] = "Tailscale is inactive."
    _TAILSCALE_CACHE["data"] = info
    _TAILSCALE_CACHE["ts"] = now
    return dict(info)


def _tailscale_run(args: list[str], timeout: int = 20) -> tuple[bool, str]:
    nsenter = shutil.which("nsenter")
    command = args
    if nsenter and os.path.exists("/proc/1/ns/mnt"):
        command = [nsenter, "-t", "1", "-m", "-u", "-i", "-n", "--", *args]
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, f"Tailscale command timed out after {timeout} seconds."
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"Could not run tailscale: {exc}"
    output = f"{result.stdout or ''}\n{result.stderr or ''}".strip()
    if result.returncode != 0:
        return False, output or "Tailscale command failed."
    return True, output


def set_tailscale_active(enabled: bool) -> tuple[bool, str]:
    invalidate_tailscale_cache()
    if enabled:
        _host_shell_result(
            "systemctl start tailscaled 2>/dev/null || service tailscaled start 2>/dev/null || true",
            timeout=20,
        )
        ok, output = _tailscale_run(["tailscale", "up"], timeout=30)
        if not ok:
            return False, output or "Could not bring Tailscale up."
    else:
        ok, output = _tailscale_run(["tailscale", "down"], timeout=15)
        if not ok:
            return False, output or "Could not bring Tailscale down."

    fresh: dict[str, Any] = {}
    for attempt in range(5):
        invalidate_tailscale_cache()
        fresh = collect_tailscale()
        if bool(fresh.get("active")) == enabled:
            break
        if attempt < 4:
            time.sleep(1)
    if bool(fresh.get("active")) != enabled:
        return False, output or "Tailscale state change was not applied."
    record_tailscale_activity()
    return True, output or f"Tailscale turned {'on' if enabled else 'off'}."


def _get_parent_block_device(device: str) -> str:
    basename = os.path.basename(device or "")
    if not basename:
        return ""
    if basename.startswith(("nvme", "mmcblk", "loop", "nbd")):
        return re.sub(r"p\d+$", "", basename)
    return re.sub(r"\d+$", "", basename)


def _sys_block_roots(name: str) -> list[str]:
    roots = [f"/sys/block/{name}", f"/proc/1/root/sys/block/{name}"]
    seen: list[str] = []
    for path in roots:
        if path not in seen:
            seen.append(path)
    return seen


def _sysfs_usb(name: str) -> bool:
    if not name or name.startswith(("loop", "ram", "zram", "dm-", "md", "sr")):
        return False
    for base in _sys_block_roots(name):
        if not os.path.isdir(base):
            continue
        try:
            real = os.path.realpath(os.path.join(base, "device"))
            if "/usb" in real.lower():
                return True
        except OSError:
            pass
        for rel in ("device/uevent", "uevent"):
            text = (_read_file_safe(os.path.join(base, rel), collapse=False) or "").upper()
            if "USB" in text or "DRIVER=USB-STORAGE" in text:
                return True
    return False


def _lsblk_transport(name: str) -> str:
    device = name if name.startswith("/dev/") else f"/dev/{name}"
    text = _host_command(["lsblk", "-no", "TRAN", device]) or ""
    return text.split("\n", 1)[0].strip().lower()


def _is_usb_drive(device: str) -> bool:
    parent = _get_parent_block_device(device)
    if not parent:
        return False
    if _sysfs_usb(parent):
        return True
    return _lsblk_transport(parent) == "usb" or _lsblk_transport(device) == "usb"


def _get_drive_label(device: str) -> str | None:
    for args in (
        ["blkid", "-o", "value", "-s", "LABEL", device],
        ["lsblk", "-no", "LABEL", device],
    ):
        label = (_host_command(args) or "").split("\n", 1)[0].strip()
        if label:
            return label
    return None


def _get_drive_firmware(device: str) -> str | None:
    parent = _get_parent_block_device(device)
    for attr in ("device/model", "device/vendor", "device/rev"):
        for base in _sys_block_roots(parent):
            value = _read_file_safe(os.path.join(base, attr))
            if value:
                return value
    model = (_host_command(["lsblk", "-no", "MODEL,VENDOR", f"/dev/{parent}"]) or "").split("\n", 1)[0].strip()
    return model or None


def _parse_mounts(path: str) -> list[tuple[str, str, str]]:
    mounts: list[tuple[str, str, str]] = []
    text = _read_file_safe(path, collapse=False)
    if not text:
        return mounts
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        device, mountpoint, fstype = parts[0], parts[1], parts[2]
        mountpoint = mountpoint.replace("\\040", " ")
        mounts.append((device, mountpoint, fstype))
    return mounts


def _host_mounts() -> list[tuple[str, str, str]]:
    seen: set[tuple[str, str]] = set()
    mounts: list[tuple[str, str, str]] = []
    for path in ("/proc/1/mounts", "/proc/mounts"):
        for device, mountpoint, fstype in _parse_mounts(path):
            key = (device, mountpoint)
            if key in seen:
                continue
            seen.add(key)
            mounts.append((device, mountpoint, fstype))
    text = _host_command(["findmnt", "-r", "-n", "-o", "SOURCE,TARGET,FSTYPE"])
    if text:
        for line in text.splitlines():
            parts = line.split()
            if len(parts) < 3:
                continue
            device, mountpoint, fstype = parts[0], parts[1].replace("\\x20", " "), parts[2]
            key = (device, mountpoint)
            if key in seen:
                continue
            seen.add(key)
            mounts.append((device, mountpoint, fstype))
    return mounts


def _looks_like_root_disk(source: str) -> bool:
    name = source.lower()
    return "mmcblk" in name or name in {"overlay", "overlay2", "/", "rootfs"}


def _device_matches(source: str, device: str) -> bool:
    if not device:
        return True
    name = os.path.basename(device)
    return source == device or source.endswith(f"/{name}") or name in source.split("/")[-1]


def _root_disk_bytes() -> int:
    try:
        stat = os.statvfs("/")
        return int(stat.f_frsize * stat.f_blocks)
    except OSError:
        return 0


def _is_root_usage(size: int) -> bool:
    root = _root_disk_bytes()
    if not root or size <= 0:
        return False
    return abs(size - root) < max(root * 0.05, 64 * 1024 ** 2)


def _parse_df_posix(text: str, device: str = "") -> tuple[int, int, int] | None:
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.lower().startswith("filesystem"):
            continue
        parts = stripped.split()
        if len(parts) < 6:
            continue
        source, size_text, used_text, avail_text = parts[0], parts[1], parts[2], parts[3]
        if device and not _device_matches(source, device):
            continue
        if _looks_like_root_disk(source):
            continue
        try:
            size, used, avail = int(size_text), int(used_text), int(avail_text)
        except ValueError:
            continue
        if size > 0 and used >= 0 and not _is_root_usage(size):
            return size, used, avail
    return None


def _parse_lsblk_usage(text: str, device: str = "") -> tuple[int, int, int] | None:
    device_name = os.path.basename(device or "")
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        source = parts[0]
        if device and not _device_matches(source, device) and os.path.basename(source) != device_name:
            continue
        if _looks_like_root_disk(source):
            continue
        numbers: list[int] = []
        for part in parts[1:]:
            try:
                numbers.append(int(part))
            except ValueError:
                continue
        if len(numbers) >= 2 and numbers[0] > 0:
            size, used = numbers[0], numbers[1]
            if used > size:
                size, used = used, size
            if _is_root_usage(size):
                continue
            avail = max(size - used, 0)
            if len(numbers) >= 3 and numbers[2] >= 0:
                avail = numbers[2] if numbers[2] <= size else avail
            return size, used, avail
        if len(numbers) == 1 and numbers[0] > 0 and not _is_root_usage(numbers[0]):
            return numbers[0], 0, numbers[0]
    return None


def _sysfs_block_bytes(device: str) -> int | None:
    name = os.path.basename(device or "")
    parent = _get_parent_block_device(device)
    paths = [
        f"/sys/class/block/{name}/size",
        f"/proc/1/root/sys/class/block/{name}/size",
    ]
    if parent:
        paths.extend(
            [
                f"/sys/block/{parent}/{name}/size",
                f"/proc/1/root/sys/block/{parent}/{name}/size",
            ]
        )
    for path in paths:
        text = _read_file_safe(path)
        if text and text.isdigit():
            return int(text) * 512
    return None


def _parse_findmnt_usage(text: str, device: str = "") -> tuple[int, int, int] | None:
    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 2:
            continue
        numbers: list[int] = []
        source = ""
        for part in parts:
            try:
                numbers.append(int(part))
            except ValueError:
                if part.startswith("/dev/"):
                    source = part
        if source and device and not _device_matches(source, device):
            continue
        if len(numbers) >= 2 and numbers[0] > 0 and numbers[1] >= 0:
            size, used = numbers[0], numbers[1]
            if used > size:
                size, used = used, size
            if _is_root_usage(size):
                continue
            return size, used, max(size - used, 0)
    return None


def _mount_usage(mountpoint: str, device: str = "") -> tuple[int, int, int] | None:
    if not device:
        return None
    parsed = _parse_df_posix(_host_stdout(["df", "-P", "-B1", device]) or "", device)
    if parsed:
        return parsed
    parsed = _parse_findmnt_usage(
        _host_stdout(["findmnt", "-b", "-n", "-o", "SIZE,USED,SOURCE", device]) or "",
        device,
    )
    if parsed:
        return parsed
    parsed = _parse_lsblk_usage(
        _host_stdout(["lsblk", "-b", "-n", "-p", "-o", "NAME,FSSIZE,FSUSED,SIZE", device]) or "",
        device,
    )
    if parsed:
        return parsed
    size = _sysfs_block_bytes(device)
    if size and not _is_root_usage(size):
        return size, 0, size
    return None


def hide_usb_mount(mountpoint: str) -> None:
    if mountpoint:
        _HIDDEN_MOUNTS[mountpoint] = time.monotonic()
        _USB_CACHE["data"] = None
        _USB_CACHE["ts"] = 0.0


def unhide_usb_mount(mountpoint: str) -> None:
    if mountpoint:
        _HIDDEN_MOUNTS.pop(mountpoint, None)
        _USB_CACHE["data"] = None
        _USB_CACHE["ts"] = 0.0


_USB_ACTIVITY_KEY = "usb_last_activity"
_BLUETOOTH_ACTIVITY_KEY = "bluetooth_last_activity"
_WIFI_ACTIVITY_KEY = "wifi_last_activity"


def _store_setting(key: str, value: str) -> None:
    from .database import db_session

    with db_session() as conn:
        conn.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


def _record_activity(key: str) -> str:
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    _store_setting(key, stamp)
    return stamp


def _get_activity(key: str) -> str:
    from .database import db_session

    try:
        with db_session() as conn:
            row = conn.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
    except Exception:
        return ""
    return (row["value"] if row else "") or ""


def record_usb_activity() -> str:
    return _record_activity(_USB_ACTIVITY_KEY)


def get_usb_last_activity() -> str:
    return _get_activity(_USB_ACTIVITY_KEY)


def record_bluetooth_activity() -> str:
    return _record_activity(_BLUETOOTH_ACTIVITY_KEY)


def get_bluetooth_last_activity() -> str:
    return _get_activity(_BLUETOOTH_ACTIVITY_KEY)


def record_wifi_activity() -> str:
    return _record_activity(_WIFI_ACTIVITY_KEY)


def get_wifi_last_activity() -> str:
    return _get_activity(_WIFI_ACTIVITY_KEY)


def record_tailscale_activity() -> str:
    return _record_activity("tailscale")


def get_tailscale_last_activity() -> str:
    return _get_activity("tailscale")


def _is_hidden_mount(mountpoint: str) -> bool:
    hidden_at = _HIDDEN_MOUNTS.get(mountpoint)
    if hidden_at is None:
        return False
    if not _findmnt_active(mountpoint):
        _HIDDEN_MOUNTS.pop(mountpoint, None)
        return False
    if time.monotonic() - hidden_at > _HIDDEN_TTL:
        _HIDDEN_MOUNTS.pop(mountpoint, None)
        return False
    return True


def _findmnt_active(mountpoint: str, device: str = "") -> bool:
    args = ["findmnt", "-n", "-o", "SOURCE,TARGET", "--target", mountpoint]
    commands: list[list[str]] = []
    nsenter = shutil.which("nsenter")
    if nsenter and os.path.exists("/proc/1/ns/mnt"):
        commands.append([nsenter, "-t", "1", "-m", "--", *args])
    commands.append(args)
    ran = False
    for command in commands:
        try:
            completed = subprocess.run(
                command,
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            continue
        ran = True
        text = f"{completed.stdout or ''}\n{completed.stderr or ''}"
        if completed.returncode != 0 or mountpoint not in text:
            return False
        if device and os.path.basename(device) not in text and device not in text:
            return False
        return True
    return not ran


def _usable_usb_mount(device: str, mountpoint: str, fstype: str) -> bool:
    if not device.startswith("/dev/"):
        return False
    if fstype.lower() in _SKIP_FS:
        return False
    if not mountpoint or mountpoint == "/":
        return False
    if any(mountpoint == prefix or mountpoint.startswith(prefix + "/") for prefix in _SKIP_MOUNT_PREFIXES):
        return False
    if not _is_usb_drive(device):
        return False
    return _findmnt_active(mountpoint, device)


def _scan_usb_drives() -> list[dict[str, Any]]:
    usb_drives: list[dict[str, Any]] = []
    seen: set[str] = set()
    try:
        for device, mountpoint, fstype in _host_mounts():
            if mountpoint in seen or not _usable_usb_mount(device, mountpoint, fstype):
                continue
            usage = _mount_usage(mountpoint, device)
            if _is_hidden_mount(mountpoint):
                if not usage:
                    continue
                _HIDDEN_MOUNTS.pop(mountpoint, None)
            if usage:
                total, used, avail = usage
                use_pct = (used / total * 100) if total > 0 else 0
                used_text = format_gb(used)
                size_text = format_gb(total)
                avail_text = format_gb(avail)
                pct_text = f"{use_pct:.1f}%"
            else:
                total = used = avail = 0
                used_text = size_text = avail_text = pct_text = "Not Available"
            usb_drives.append(
                {
                    "device": device,
                    "mountpoint": mountpoint,
                    "fstype": fstype,
                    "label": _get_drive_label(device) or "Unknown",
                    "firmware": _get_drive_firmware(device) or "Unknown",
                    "used": used_text,
                    "size": size_text,
                    "avail": avail_text,
                    "use_pct": pct_text,
                    "used_bytes": used,
                    "total_bytes": total,
                    "avail_bytes": avail,
                    "status": "mounted",
                }
            )
            seen.add(mountpoint)
    except Exception:
        return usb_drives
    usb_drives.sort(key=lambda item: item.get("mountpoint") or "")
    return usb_drives


def collect_usb_drives() -> list[dict[str, Any]]:
    now = time.monotonic()
    cached = _USB_CACHE["data"]
    if cached is not None and now - _USB_CACHE["ts"] < _USB_CACHE_TTL:
        return [dict(item) for item in cached]
    drives = _scan_usb_drives()
    _USB_CACHE["data"] = drives
    _USB_CACHE["ts"] = now
    return [dict(item) for item in drives]


_collect_lock = threading.Lock()


def invalidate_server_info_cache() -> None:
    with _collect_lock:
        _CACHE["data"] = None
        _CACHE["ts"] = 0.0
        _USB_CACHE["data"] = None
        _USB_CACHE["ts"] = 0.0


def _parse_temp_c(value: str | None) -> float | None:
    match = re.search(r"(-?\d+(?:\.\d+)?)", value or "")
    if not match:
        return None
    try:
        return round(float(match.group(1)), 1)
    except ValueError:
        return None


def collect_resource_metrics() -> dict[str, Any]:
    """Lightweight CPU/RAM/swap/disk/temperature sample for trend history."""
    metrics: dict[str, Any] = {
        "cpu_pct": None,
        "ram_pct": None,
        "swap_pct": None,
        "disk_pct": None,
        "temp_c": None,
    }
    try:
        import psutil

        sample = _sample_cpu_percent()
        if sample is not None:
            metrics["cpu_pct"] = round(sample, 1)
        metrics["ram_pct"] = round(psutil.virtual_memory().percent, 1)
        swap = _swap_usage()
        if swap:
            metrics["swap_pct"] = round((swap[1] / swap[0]) * 100, 1)
        metrics["disk_pct"] = round(psutil.disk_usage("/").percent, 1)
    except Exception:
        pass
    temp, _ = read_pmic_temperature()
    metrics["temp_c"] = _parse_temp_c(temp)
    return metrics


def _collect_server_info_uncached() -> dict[str, Any]:
    hostname = settings.server_hostname.strip() or socket.gethostname() or "Not Available"
    cpu = "Not Available"
    cpu_detail = "Not Available"
    ram = "Not Available"
    ram_detail = "Not Available"
    swap = "Not Available"
    swap_detail = "Not Available"
    disk = "Not Available"
    disk_detail = "Not Available"
    cpu_pct: float | None = None
    ram_pct: float | None = None
    disk_pct: float | None = None
    temp, temp_detail = read_pmic_temperature()
    temp_c = _parse_temp_c(temp)
    power = read_power_delivery()
    uptime = "Not Available"
    system_info = collect_system_info()

    try:
        import psutil

        sample = _sample_cpu_percent()
        cores = psutil.cpu_count(logical=True) or 0
        model = cpu_model_name()
        if sample is not None:
            cpu = f"{sample:.1f}%"
            cpu_pct = round(sample, 1)
        cpu_detail = model if model != "Not Available" else "Not Available"
        if cores and cpu_detail != "Not Available":
            cpu_detail = f"{cpu_detail} · {cores} cores"
        elif cores:
            cpu_detail = f"{cores} cores"
        memory = psutil.virtual_memory()
        ram = f"{memory.percent:.1f}%"
        ram_pct = round(memory.percent, 1)
        ram_detail = f"{format_bytes(memory.used)} / {format_bytes(memory.total)}"
        swap_usage = _swap_usage()
        if swap_usage:
            swap_total, swap_used = swap_usage
            swap = f"{(swap_used / swap_total) * 100:.1f}%"
            swap_detail = f"{format_bytes(swap_used)} / {format_bytes(swap_total)}"
        else:
            swap = "None"
            swap_detail = "No swap configured"
        disk_stat = psutil.disk_usage("/")
        disk = f"{disk_stat.percent:.1f}%"
        disk_pct = round(disk_stat.percent, 1)
        disk_detail = f"{format_bytes(disk_stat.used)} / {format_bytes(disk_stat.total)}"
        elapsed = max(int(time.time() - psutil.boot_time()), 0)
        days, rem = divmod(elapsed, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, _ = divmod(rem, 60)
        uptime = f"{days}d {hours}h {minutes}m"
    except Exception:
        pass

    result = {
        "hostname": hostname,
        "cpu": cpu,
        "cpu_detail": cpu_detail,
        "cpu_pct": cpu_pct,
        "ram": ram,
        "ram_detail": ram_detail,
        "ram_pct": ram_pct,
        "swap": swap,
        "swap_detail": swap_detail,
        "disk": disk,
        "disk_detail": disk_detail,
        "disk_pct": disk_pct,
        "temp": temp,
        "temp_detail": temp_detail,
        "temp_c": temp_c,
        "power": power["status"],
        "power_raw": power["raw"],
        "power_detail": power["detail"],
        "power_voltage": power["voltage"],
        "power_voltage_v": power["voltage_v"],
        "power_voltage_state": power["voltage_state"],
        "power_alert": power["alert"],
        "power_last_warning": power["last_warning"],
        "uptime": uptime,
        "device_model": system_info["device_model"],
        "os_pretty_name": system_info["os_pretty_name"],
        "kernel_arch": system_info["kernel_arch"],
        "pid": os.getpid(),
        "status": "online",
        "dashboard_name": settings.dashboard_name,
        "dashboard_subtitle": settings.dashboard_subtitle,
        "usb_drives": collect_usb_drives(),
        "usb_last_activity": get_usb_last_activity(),
        "bluetooth": collect_bluetooth(),
        "bluetooth_last_activity": get_bluetooth_last_activity(),
        "wifi": collect_wifi(),
        "wifi_last_activity": get_wifi_last_activity(),
        "tailscale": collect_tailscale(),
        "tailscale_last_activity": get_tailscale_last_activity(),
    }
    _CACHE["data"] = result
    _CACHE["ts"] = time.monotonic()
    return result


def collect_server_info(refresh: bool = False) -> dict[str, Any]:
    if not refresh:
        cached = _CACHE["data"]
        if cached and time.monotonic() - _CACHE["ts"] < _CACHE_TTL:
            return dict(cached)
    with _collect_lock:
        if not refresh:
            cached = _CACHE["data"]
            if cached and time.monotonic() - _CACHE["ts"] < _CACHE_TTL:
                return dict(cached)
        return _collect_server_info_uncached()
