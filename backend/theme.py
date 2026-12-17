"""Theme backend — make the UI adopt the system's GTK theme colours.

We ask GTK itself for the active theme's named colours (theme_bg_color,
theme_fg_color, theme_selected_bg_color, ...) and derive HyprControl's whole
palette from them, so the window matches whatever the user runs (Everforest,
Gruvbox, Adwaita, ...). Resolution runs in a short-lived subprocess so it never
touches GTK from the Flask thread while the main WebKit window's GTK loop is
running. If GTK can't be queried (no display, PyGObject missing), we fall back
to parsing the theme's gtk.css, and finally to the built-in palette.
"""
import json
import subprocess
import sys
import re
from pathlib import Path

from backend import appearance

SETTINGS_PATH = Path.home() / ".config" / "hyprcontrol" / "settings.json"

# CSS variables the UI exposes (see ui/css/style.css :root). We emit exactly
# these keys so the frontend can map key -> --key.
PALETTE_KEYS = [
    "bg", "surface", "overlay", "overlay2",
    "accent", "accent-dim", "accent-glow", "accent-fg",
    "terra", "mauve", "sky",
    "text", "muted", "faint", "success",
]

_cache: dict = {}   # {theme_name: payload}


# ── settings (self-config) ────────────────────────────────────
def _load_settings() -> dict:
    try:
        return json.loads(SETTINGS_PATH.read_text())
    except Exception:
        return {}


def _save_settings(data: dict):
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(data, indent=2))


def get_match_system() -> bool:
    return bool(_load_settings().get("match_system", True))


def set_match_system(state: bool):
    d = _load_settings()
    d["match_system"] = bool(state)
    _save_settings(d)


# ── colour maths ──────────────────────────────────────────────
def _hex_to_rgb(h: str):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _rgb_to_hex(rgb):
    return "#{:02x}{:02x}{:02x}".format(*(max(0, min(255, int(round(c)))) for c in rgb))


def _mix(c1: str, c2: str, t: float) -> str:
    """Blend c1 toward c2 by t (0..1)."""
    a, b = _hex_to_rgb(c1), _hex_to_rgb(c2)
    return _rgb_to_hex(tuple(a[i] + (b[i] - a[i]) * t for i in range(3)))


def _luminance(h: str) -> float:
    r, g, b = (c / 255 for c in _hex_to_rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _rgba(h: str, a: float) -> str:
    r, g, b = _hex_to_rgb(h)
    return f"rgba({r},{g},{b},{a})"


def _rgb_to_hsl(h):
    r, g, b = (c / 255 for c in _hex_to_rgb(h))
    mx, mn = max(r, g, b), min(r, g, b)
    l = (mx + mn) / 2
    if mx == mn:
        return 0.0, 0.0, l
    d = mx - mn
    s = d / (2 - mx - mn) if l > 0.5 else d / (mx + mn)
    if mx == r:
        hh = (g - b) / d + (6 if g < b else 0)
    elif mx == g:
        hh = (b - r) / d + 2
    else:
        hh = (r - g) / d + 4
    return hh / 6, s, l


def _hsl_to_rgb(hh, s, l):
    if s == 0:
        v = l * 255
        return _rgb_to_hex((v, v, v))

    def hue(p, q, t):
        t %= 1
        if t < 1 / 6: return p + (q - p) * 6 * t
        if t < 1 / 2: return q
        if t < 2 / 3: return p + (q - p) * (2 / 3 - t) * 6
        return p

    q = l * (1 + s) if l < 0.5 else l + s - l * s
    p = 2 * l - q
    r = hue(p, q, hh + 1 / 3)
    g = hue(p, q, hh)
    b = hue(p, q, hh - 1 / 3)
    return _rgb_to_hex((r * 255, g * 255, b * 255))


def _rotate_hue(h: str, degrees: float, sat_scale: float = 1.0) -> str:
    hh, s, l = _rgb_to_hsl(h)
    return _hsl_to_rgb((hh + degrees / 360.0) % 1.0, min(1.0, s * sat_scale), l)


# ── GTK colour resolution (subprocess) ────────────────────────
_GTK_PROBE = r"""
import json
try:
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk
    Gtk.init_check([])
    sc = Gtk.OffscreenWindow().get_style_context()
    names = ["theme_bg_color", "theme_fg_color", "theme_base_color",
             "theme_text_color", "theme_selected_bg_color",
             "theme_selected_fg_color", "error_color", "warning_color",
             "success_color", "borders"]
    out = {}
    for n in names:
        ok, c = sc.lookup_color(n)
        if ok:
            out[n] = "#{:02x}{:02x}{:02x}".format(
                round(c.red * 255), round(c.green * 255), round(c.blue * 255))
    print(json.dumps(out))
except Exception as e:
    print(json.dumps({"__error__": str(e)}))
"""


def _resolve_via_gtk() -> dict:
    try:
        r = subprocess.run([sys.executable, "-c", _GTK_PROBE],
                           capture_output=True, text=True, timeout=8)
        data = json.loads(r.stdout.strip() or "{}")
        if "__error__" in data or "theme_bg_color" not in data:
            return {}
        return data
    except Exception:
        return {}


def _find_gtk_css(theme_name: str):
    roots = [Path.home() / ".themes", Path.home() / ".local/share/themes",
             Path("/usr/share/themes")]
    for root in roots:
        for sub in ("gtk-3.0/gtk.css", "gtk-3.0/gtk-dark.css"):
            p = root / theme_name / sub
            if p.exists():
                return p
    return None


def _resolve_via_css(theme_name: str) -> dict:
    p = _find_gtk_css(theme_name)
    if not p:
        return {}
    try:
        text = p.read_text(errors="ignore")
    except Exception:
        return {}
    out = {}
    for m in re.finditer(r"@define-color\s+(\w+)\s+(#[0-9a-fA-F]{3,8})", text):
        name, val = m.group(1), m.group(2)
        if name in ("theme_bg_color", "theme_fg_color", "theme_base_color",
                    "theme_text_color", "theme_selected_bg_color",
                    "theme_selected_fg_color", "error_color", "success_color"):
            out[name] = val[:7]
    return out if "theme_bg_color" in out else {}


# ── palette derivation ────────────────────────────────────────
def _derive(base: dict) -> dict:
    bg = base.get("theme_bg_color", "#1a0f14")
    fg = base.get("theme_fg_color", "#e8ddd0")
    accent = base.get("theme_selected_bg_color", "#d4914a")
    dark = _luminance(bg) < 0.5
    # contrast direction: mix bg toward fg for surfaces
    p = {
        "bg":          bg,
        "surface":     _mix(bg, fg, 0.06),
        "overlay":     _mix(bg, fg, 0.12),
        "overlay2":    _mix(bg, fg, 0.18),
        "accent":      accent,
        "accent-dim":  _mix(accent, bg, 0.45),
        "accent-glow": _rgba(accent, 0.15),
        # readable text/icon colour to sit on top of the accent
        "accent-fg":   "#12161a" if _luminance(accent) > 0.55 else "#f6f2ea",
        "text":        fg,
        "muted":       _mix(fg, bg, 0.45),
        "faint":       _mix(fg, bg, 0.72),
        # secondary accents: harmonised rotations of the theme accent so they
        # tie into the palette instead of clashing.
        "sky":         _rotate_hue(accent, 90, 0.85),
        "mauve":       _rotate_hue(accent, 200, 0.7),
        "terra":       base.get("error_color", _rotate_hue(accent, 150, 1.0)),
        "success":     base.get("success_color", _rotate_hue(accent, 40, 0.9)),
    }
    return p


def resolve_palette() -> dict:
    """Return the theme payload for the active GTK theme (with caching)."""
    theme = appearance.get_gtk_theme()
    if theme in _cache:
        return _cache[theme]

    base = _resolve_via_gtk()
    source = "gtk"
    if not base:
        base = _resolve_via_css(theme)
        source = "gtkcss"
    if not base:
        payload = {"source": "builtin", "theme": theme, "colors": {}}
    else:
        payload = {"source": source, "theme": theme, "colors": _derive(base)}

    _cache[theme] = payload
    return payload


def get_theme() -> dict:
    """Endpoint payload: respects the match_system preference."""
    match = get_match_system()
    if not match:
        return {"match_system": False, "source": "builtin",
                "theme": appearance.get_gtk_theme(), "colors": {}}
    payload = resolve_palette()
    payload["match_system"] = True
    return payload
