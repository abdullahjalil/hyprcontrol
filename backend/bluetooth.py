"""Bluetooth backend — wraps bluetoothctl"""
import subprocess
import re


def _run(cmd: list) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
        return r.stdout.strip()
    except Exception:
        return ""


def _bluetoothctl(commands: list) -> str:
    """Send commands to bluetoothctl interactively."""
    input_str = "\n".join(commands) + "\n"
    try:
        r = subprocess.run(
            ["bluetoothctl"],
            input=input_str,
            capture_output=True, text=True, timeout=10
        )
        return r.stdout
    except Exception:
        return ""


def is_enabled() -> bool:
    out = _run(["bluetoothctl", "show"])
    for line in out.splitlines():
        if "Powered:" in line:
            return "yes" in line.lower()
    return False


def set_enabled(state: bool):
    _bluetoothctl([f"power {'on' if state else 'off'}"])


_TYPE_MAP = {
    "audio-headset":    "Headset",
    "audio-headphones": "Headphones",
    "audio-card":       "Speaker",
    "input-keyboard":   "Keyboard",
    "input-mouse":      "Mouse",
    "input-gaming":     "Controller",
    "phone":            "Phone",
    "computer":         "Computer",
}


def get_devices() -> list:
    """All known devices with live paired/connected state.

    Reads every device's info in a SINGLE bluetoothctl session instead of one
    session per device — the old N+1 approach was slow and, under the panel's
    polling, overlapping sessions made the connected state unreliable (rows
    stuck on "Connecting…"). Deduplicated by MAC.
    """
    listing = _run(["bluetoothctl", "devices"])
    order, names = [], {}
    for line in listing.splitlines():
        m = re.match(r"Device\s+([0-9A-F:]{17})\s+(.+)", line.strip())
        if m and m.group(1) not in names:
            names[m.group(1)] = m.group(2)
            order.append(m.group(1))
    if not order:
        return []

    out = _bluetoothctl([f"info {mac}" for mac in order] + ["quit"])
    info = {mac: {"connected": False, "paired": False, "type": "Device"} for mac in order}
    cur = None
    for line in out.splitlines():
        s = line.strip()
        dm = re.match(r"Device\s+([0-9A-F:]{17})", s)
        if dm and dm.group(1) in info:
            cur = dm.group(1)
            continue
        if cur is None:
            continue
        if s.startswith("Connected:"):
            info[cur]["connected"] = s.lower().endswith("yes")
        elif s.startswith("Paired:") or s.startswith("Bonded:"):
            if s.lower().endswith("yes"):
                info[cur]["paired"] = True
        elif s.startswith("Icon:"):
            info[cur]["type"] = _TYPE_MAP.get(s.split("Icon:")[-1].strip(), "Device")

    return [{"mac": mac, "name": names[mac], **info[mac]} for mac in order]


def connect(mac: str) -> bool:
    out = _bluetoothctl([f"connect {mac}", "quit"])
    return "Connection successful" in out or "Connected: yes" in out


def disconnect(mac: str) -> bool:
    out = _bluetoothctl([f"disconnect {mac}", "quit"])
    return "Successful disconnected" in out or "Connected: no" in out


def pair(mac: str) -> bool:
    out = _bluetoothctl([f"pair {mac}", "quit"])
    return "Pairing successful" in out


def remove(mac: str) -> bool:
    out = _bluetoothctl([f"remove {mac}", "quit"])
    return "Device has been removed" in out


def start_scan(duration: int = 20) -> bool:
    """Start background discovery for `duration` seconds (non-blocking).

    `bluetoothctl devices` only lists already-known devices, so to find new
    ones we must actively scan. `--timeout` makes bluetoothctl run the scan for
    N seconds then exit on its own, so we fire-and-forget and let the frontend
    poll /status while it runs.
    """
    try:
        subprocess.Popen(
            ["bluetoothctl", "power", "on"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        subprocess.Popen(
            ["bluetoothctl", "--timeout", str(int(duration)), "scan", "on"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False
