"""Wallpaper browser backend — folder browsing, native pickers, saved locations, thumbnails."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".jxl"}

CONFIG_FILE = Path.home() / ".config" / "hyprcontrol" / "wallpaper.json"
THUMB_DIR = Path.home() / ".cache" / "hyprcontrol" / "thumbs"
THUMB_SIZE = (400, 225)

DEFAULT_LOCATIONS = [
    Path.home() / "Pictures" / "Wallpapers",
    Path.home() / "Pictures" / "wallpapers",
    Path.home() / "wallpapers",
    Path.home() / "Wallpapers",
    Path.home() / "Pictures",
    Path("/usr/share/backgrounds"),
    Path("/usr/share/wallpapers"),
]


# ── Config (last folder + saved locations) ────────────────────

def _load_config() -> dict:
    try:
        return json.loads(CONFIG_FILE.read_text())
    except Exception:
        return {}


def _save_config(cfg: dict):
    CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2))


def get_last_folder() -> str:
    last = _load_config().get("last_folder")
    if last and Path(last).is_dir():
        return last
    for d in DEFAULT_LOCATIONS:
        if d.is_dir():
            return str(d)
    return str(Path.home())


def set_last_folder(path: str):
    cfg = _load_config()
    cfg["last_folder"] = path
    _save_config(cfg)


def get_saved_locations() -> list:
    return [p for p in _load_config().get("saved", []) if Path(p).is_dir()]


def add_saved_location(path: str) -> list:
    p = str(Path(path).expanduser().resolve())
    cfg = _load_config()
    saved = cfg.get("saved", [])
    if p not in saved and Path(p).is_dir():
        saved.append(p)
    cfg["saved"] = saved
    _save_config(cfg)
    return get_saved_locations()


def remove_saved_location(path: str) -> list:
    cfg = _load_config()
    cfg["saved"] = [p for p in cfg.get("saved", []) if p != path]
    _save_config(cfg)
    return get_saved_locations()


def get_locations() -> dict:
    """Built-in quick locations that exist, plus the user's saved ones."""
    builtin, seen = [], set()
    for d in DEFAULT_LOCATIONS:
        if d.is_dir():
            r = str(d.resolve())
            if r not in seen:
                seen.add(r)
                builtin.append({"name": _pretty(d), "path": str(d)})
    saved = [{"name": _pretty(Path(p)), "path": p} for p in get_saved_locations()]
    return {"builtin": builtin, "saved": saved}


def _pretty(p: Path) -> str:
    try:
        return "~/" + str(p.relative_to(Path.home())) if p != Path.home() else "~"
    except ValueError:
        return str(p)


# ── Browsing ──────────────────────────────────────────────────

def is_image(p: Path) -> bool:
    return p.suffix.lower() in IMAGE_EXTS


def browse(path: str, recursive: bool = False, show_hidden: bool = False,
           limit: int = 2000) -> dict:
    """List sub-folders and images in a folder."""
    d = Path(path or get_last_folder()).expanduser()
    try:
        d = d.resolve()
    except Exception:
        pass
    if not d.is_dir():
        return {"ok": False, "error": f"Not a folder: {d}", "path": str(d)}

    folders, images, truncated = [], [], False
    try:
        entries = sorted(d.iterdir(), key=lambda e: e.name.lower())
    except PermissionError:
        return {"ok": False, "error": f"Permission denied: {d}", "path": str(d)}

    for e in entries:
        if not show_hidden and e.name.startswith("."):
            continue
        try:
            if e.is_dir():
                folders.append({"name": e.name, "path": str(e),
                                "count": _quick_count(e)})
            elif e.is_file() and is_image(e):
                images.append(str(e))
        except OSError:
            continue

    if recursive:
        images = []
        for root, dirs, files in os.walk(d):
            if not show_hidden:
                dirs[:] = [x for x in dirs if not x.startswith(".")]
            dirs.sort(key=str.lower)
            for f in sorted(files, key=str.lower):
                if (show_hidden or not f.startswith(".")) and is_image(Path(f)):
                    images.append(os.path.join(root, f))
                    if len(images) >= limit:
                        truncated = True
                        break
            if truncated:
                break
    elif len(images) > limit:
        images, truncated = images[:limit], True

    set_last_folder(str(d))
    parent = str(d.parent) if d.parent != d else None
    return {"ok": True, "path": str(d), "parent": parent, "folders": folders,
            "images": images, "truncated": truncated}


def _quick_count(d: Path, cap: int = 999) -> int:
    """Number of images directly inside a folder (cheap, capped)."""
    n = 0
    try:
        with os.scandir(d) as it:
            for e in it:
                if e.is_file() and is_image(Path(e.name)):
                    n += 1
                    if n >= cap:
                        break
    except OSError:
        pass
    return n


# ── Native pickers ────────────────────────────────────────────

_GTK_PICKER = r"""
import sys, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
mode, start = sys.argv[1], sys.argv[2]
action = Gtk.FileChooserAction.SELECT_FOLDER if mode == "folder" else Gtk.FileChooserAction.OPEN
title = "Choose wallpaper folder" if mode == "folder" else "Choose wallpaper image"
dlg = Gtk.FileChooserDialog(title=title, action=action)
dlg.add_buttons("Cancel", Gtk.ResponseType.CANCEL, "Select", Gtk.ResponseType.OK)
dlg.set_current_folder(start)
if mode != "folder":
    f = Gtk.FileFilter(); f.set_name("Images")
    for ext in ("jpg","jpeg","png","webp","bmp","gif","jxl"):
        f.add_pattern("*." + ext); f.add_pattern("*." + ext.upper())
    dlg.add_filter(f)
if dlg.run() == Gtk.ResponseType.OK:
    print(dlg.get_filename())
"""


def pick(mode: str = "folder", start: str = "") -> dict:
    """Open a native folder/file chooser. Returns {"ok", "path"} or a cancel/error."""
    start = start if start and Path(start).is_dir() else get_last_folder()
    folder = mode == "folder"
    start_slash = start.rstrip("/") + "/"

    candidates = []
    if shutil.which("zenity"):
        cmd = ["zenity", "--file-selection", f"--filename={start_slash}",
               "--title=" + ("Choose wallpaper folder" if folder else "Choose wallpaper image")]
        if folder:
            cmd.append("--directory")
        else:
            cmd.append("--file-filter=Images | *.jpg *.jpeg *.png *.webp *.bmp *.gif *.jxl "
                       "*.JPG *.JPEG *.PNG *.WEBP")
        candidates.append(cmd)
    if shutil.which("kdialog"):
        candidates.append(["kdialog", "--getexistingdirectory", start] if folder else
                          ["kdialog", "--getopenfilename", start,
                           "*.jpg *.jpeg *.png *.webp *.bmp *.gif *.jxl|Images"])
    if shutil.which("yad"):
        cmd = ["yad", "--file", f"--filename={start_slash}", "--width=900", "--height=600"]
        if folder:
            cmd.append("--directory")
        candidates.append(cmd)
    # Always-available fallback: GTK via PyGObject (already used by the app window)
    candidates.append([sys.executable, "-c", _GTK_PICKER, mode, start])

    for cmd in candidates:
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        except Exception:
            continue
        out = r.stdout.strip().splitlines()
        if r.returncode == 0 and out:
            return {"ok": True, "path": out[-1].strip()}
        # zenity/kdialog/yad return 1 on cancel; the GTK fallback prints nothing.
        if r.returncode in (0, 1, 252) and "Traceback" not in r.stderr:
            return {"ok": False, "cancelled": True}
    return {"ok": False, "error": "No file chooser available (install zenity or kdialog)"}


def open_in_file_manager(path: str) -> bool:
    p = Path(path)
    if p.is_file():
        p = p.parent
    if not p.is_dir():
        return False
    try:
        subprocess.Popen(["xdg-open", str(p)], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        return True
    except Exception:
        return False


# ── Thumbnails ────────────────────────────────────────────────

def thumbnail(path: str):
    """Return a cached JPEG thumbnail path, or None if Pillow is unavailable/fails."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None
    src = Path(path)
    try:
        st = src.stat()
    except OSError:
        return None
    key = hashlib.sha1(f"{src}:{st.st_mtime_ns}:{st.st_size}".encode()).hexdigest()
    out = THUMB_DIR / f"{key}.jpg"
    if out.exists():
        return out
    try:
        THUMB_DIR.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as im:
            im.draft("RGB", (THUMB_SIZE[0] * 2, THUMB_SIZE[1] * 2))
            im = ImageOps.exif_transpose(im).convert("RGB")
            im = ImageOps.fit(im, THUMB_SIZE, Image.LANCZOS)
            tmp = out.with_suffix(".tmp")
            im.save(tmp, "JPEG", quality=82)
            tmp.replace(out)
        return out
    except Exception:
        return None
