<div align="center">

```
██╗  ██╗██╗   ██╗██████╗ ██████╗  ██████╗ ██████╗ ███╗   ██╗████████╗██████╗  ██████╗ ██╗     
██║  ██║╚██╗ ██╔╝██╔══██╗██╔══██╗██╔════╝██╔═══██╗████╗  ██║╚══██╔══╝██╔══██╗██╔═══██╗██║     
███████║ ╚████╔╝ ██████╔╝██████╔╝██║     ██║   ██║██╔██╗ ██║   ██║   ██████╔╝██║   ██║██║     
██╔══██║  ╚██╔╝  ██╔═══╝ ██╔══██╗██║     ██║   ██║██║╚██╗██║   ██║   ██╔══██╗██║   ██║██║     
██║  ██║   ██║   ██║     ██║  ██║╚██████╗╚██████╔╝██║ ╚████║   ██║   ██║  ██║╚██████╔╝███████╗
╚═╝  ╚═╝   ╚═╝   ╚═╝     ╚═╝  ╚═╝ ╚═════╝ ╚═════╝ ╚═╝  ╚═══╝   ╚═╝   ╚═╝  ╚═╝ ╚═════╝ ╚══════╝
```

**A settings panel for Hyprland — because you deserve better than editing config files by hand.**

[![License](https://img.shields.io/github/license/abdullahjalil/hyprcontrol?color=c95f2e&style=flat-square)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.10%2B-d4914a?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Arch](https://img.shields.io/badge/arch-linux-1793d1?style=flat-square&logo=archlinux&logoColor=white)](https://archlinux.org)
[![Hyprland](https://img.shields.io/badge/hyprland-compatible-c4a0b8?style=flat-square)](https://hyprland.org)

</div>

---

<div align="center">

*Flask backend · WebKit2GTK window · Desert Dusk palette — or your own GTK theme*

</div>

---

## ⬡ What is this

HyprControl is a GUI control center for Hyprland — inspired by GNOME Settings but built for the tiling workflow. It wraps `nmcli`, `bluetoothctl`, `hyprctl`, `wpctl` and friends behind a clean web-based interface that opens in a native WebKit2 window.

No GTK widget styling fights. No config file spelunking for basic settings. Changes to Hyprland window rules apply **live** via `hyprctl keyword` — you see them instantly.

---

## ◈ Panels

| Panel | Controls |
|-------|----------|
| **Wi-Fi** | Scan networks · connect with password · IP / gateway / DNS info · auto-refresh after connecting |
| **Bluetooth** | Paired devices · active scan for new devices · pair / connect / disconnect / forget |
| **Wallpaper** | Browse **any folder** · native folder / image picker · saved locations · subfolder & hidden-file toggles · filter · cached thumbnails · set via hyprpaper |
| **Appearance** | GTK theme · icon theme · cursor · font · **match system GTK theme** toggle |
| **Display** | Resolution · refresh rate · scale · VRR · rotation |
| **Audio** | Output / input device · volume · mute · PipeWire |
| **Power** | Idle timeouts · lock · suspend · reboot · shutdown |
| **Keyboard** | Layout · variant · repeat delay / rate · Caps→Esc · Num Lock · shortcut reference |
| **Hyprland** | Borders · gaps · blur · animation speed / curve · touchpad · layout — **applied live** |

---

## ◈ Requirements

Arch Linux (or an Arch-based distro) running Hyprland. The installer pulls these in for you:

**Required**

```bash
sudo pacman -S python python-gobject python-flask \
               gtk3 webkit2gtk-4.1 \
               networkmanager bluez bluez-utils hyprpaper
```

**Optional** — each unlocks a feature, nothing breaks without them

| Package | Used for |
|---------|----------|
| `python-pillow` | Fast, cached wallpaper thumbnails (`~/.cache/hyprcontrol/thumbs`) |
| `zenity` | Native folder / image picker in the Wallpaper panel (`kdialog` or `yad` also work; falls back to a GTK dialog) |
| `wireplumber` / `libpulse` | `wpctl` / `pactl` for the Audio panel |
| `xdg-utils` | "Open folder" in your file manager |

> Make sure NetworkManager and bluetooth are running:
> ```bash
> sudo systemctl enable --now NetworkManager bluetooth
> ```

---

## ◈ Install

```bash
git clone https://github.com/abdullahjalil/hyprcontrol
cd hyprcontrol
chmod +x install.sh
./install.sh
```

The installer:

- installs required **and** optional dependencies with `pacman --needed`
- copies the app to `~/.local/share/hyprcontrol` (stopping a running instance first)
- creates a launcher at `~/.local/bin/hyprcontrol`
- installs a `.desktop` entry so it shows up in your app launcher
- checks that NetworkManager, bluetooth, `hyprctl` and `hyprpaper` are available, and that `~/.local/bin` is on your `PATH`

### Installer options

| Flag | What it does |
|------|--------------|
| *(none)* | Install / update — dependencies + app |
| `--no-deps` | Skip `pacman`, just (re)install the app files |
| `--minimal` | Install required dependencies only, no optional extras |
| `--uninstall` | Remove the app, launcher and desktop entry — keeps your settings |
| `--purge` | Uninstall **and** delete `~/.config/hyprcontrol` and `~/.cache/hyprcontrol` |
| `--help` | Show usage |

### Updating

```bash
cd hyprcontrol
git pull
./install.sh --no-deps
```

### Uninstalling

```bash
./install.sh --uninstall   # or --purge to also remove settings & cache
```

---

## ◈ Usage

```bash
hyprcontrol
```

Add a keybind. If you're on the classic `hyprland.conf`:

```ini
bind = SUPER, S, exec, hyprcontrol
```

Or, on a Hyprland 0.55+ Lua config (`hyprland.lua`):

```lua
hl.bind("SUPER + S", hl.dsp.exec_cmd("hyprcontrol"))
```

---

## ◈ How it works

```
┌─────────────────────────────────────────────────────┐
│  WebKit2 GTK3 window                                │
│  ┌───────────────────────────────────────────────┐  │
│  │  localhost:7779  (Flask server)               │  │
│  │                                               │  │
│  │  ui/index.html  ──▶  ui/css/style.css         │  │
│  │                 ──▶  ui/js/panels/*.js        │  │
│  │                       │                       │  │
│  │                       ▼  JSON API             │  │
│  │              server.py  /api/*                │  │
│  │                       │                       │  │
│  │                       ▼                       │  │
│  │         backend/  wifi · bluetooth · audio    │  │
│  │                   display · hyprland · power  │  │
│  └───────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────┘
```

- **`main.py`** — launches GTK3 + WebKit2 window; falls back to Chromium `--app` mode or default browser
- **`server.py`** — Flask on `localhost:7779`; serves the UI files and a REST API
- **`backend/`** — thin Python wrappers around system CLI tools
- **`backend/theme.py`** — reads your active GTK theme's colours and maps them onto the UI palette
- **`backend/wallpaper.py`** — folder browsing, saved locations, native file pickers, thumbnail cache
- **`ui/`** — vanilla HTML / CSS / JS, no framework, Desert Dusk palette by default

---

## ◈ Hyprland 0.55+ / Lua configs

Hyprland 0.55 deprecated the classic `hyprland.conf` (hyprlang) format in favour
of a Lua config at `~/.config/hypr/hyprland.lua`. If a `.lua` file exists it is
the active config and any `.conf` beside it is ignored.

HyprControl handles both, transparently:

- **Reads** go through `hyprctl getoption` / `hyprctl binds` / `hyprctl monitors`,
  so the panels reflect your **live** settings no matter which format you use.
- **Config detection** (`backend/hyprconf.py`) mirrors Hyprland's own rule —
  Lua wins if present, else `.conf`. The active path and format are shown in the
  Hyprland panel.
- **Persistence** ("Save to config" in the Hyprland panel) writes a single,
  clearly-delimited *managed block* in the matching syntax — `hl.config({…})` for
  Lua, `key = value` for hyprlang — appended to your active config. Your own
  hand-written config is never rewritten; the block is replaced in place on each
  save. Live tweaks (sliders/toggles) still apply instantly via `hyprctl keyword`
  without touching any file.

---

## ◈ Theming

By default HyprControl **matches your system GTK theme**. It asks GTK for the
active theme's named colours (`theme_bg_color`, `theme_fg_color`,
`theme_selected_bg_color`, …) and derives the whole UI palette from them — so
it looks at home on Everforest, Gruvbox, Catppuccin, Adwaita and friends. If
GTK can't be queried it parses the theme's `gtk.css`, and failing that falls
back to the built-in Desert Dusk palette.

Prefer the built-in look? Turn off **Appearance → Match system GTK theme**.
Changing your GTK theme from the Appearance panel re-themes the window instantly.

---

## ◈ Palette

The built-in Desert Dusk palette, used when *Match system GTK theme* is off:

```
  bg          #1a0f14   deep plum-black
  surface     #221318   cards, sidebar
  accent      #d4914a   amber sand
  terracotta  #c95f2e   errors, destructive actions
  mauve       #c4a0b8   secondary highlights
  sky         #7a8fa0   info, links
  text        #e8ddd0   warm off-white
  muted       #9a8880   secondary text
```

---

## ◈ Troubleshooting

**App does not open a window**
GTK3 + WebKit2 failed — it will fall back to Chromium `--app` mode or your browser. Check terminal output for the URL (`http://localhost:7779`) and open manually.

**Wi-Fi not scanning**
```bash
sudo systemctl start NetworkManager
```

**Bluetooth devices not showing**
```bash
sudo systemctl start bluetooth
```

**Hyprland settings not applying**
Make sure Hyprland is running and `hyprctl` is in your `$PATH`.

**Bluetooth scan finds nothing new**
Scanning runs for ~20 seconds in the background — keep the panel open. Make sure the adapter isn't soft-blocked: `rfkill unblock bluetooth`.

**Wallpaper thumbnails are slow**
Install Pillow (`sudo pacman -S python-pillow`) — thumbnails are then generated once and cached in `~/.cache/hyprcontrol/thumbs`.

**"No file chooser available"**
Install `zenity` (or `kdialog` / `yad`).

**Colours look wrong**
Toggle **Appearance → Match system GTK theme** off to use the built-in palette.

**Changes didn't show up after updating**
Re-run `./install.sh --no-deps` — it stops the running instance and copies the new files. Then launch `hyprcontrol` again.

---

## ◈ Files

| Path | Contents |
|------|----------|
| `~/.local/share/hyprcontrol/` | Installed app |
| `~/.local/bin/hyprcontrol` | Launcher |
| `~/.local/share/applications/hyprcontrol.desktop` | App-launcher entry |
| `~/.config/hyprcontrol/settings.json` | App settings (e.g. match system theme) |
| `~/.config/hyprcontrol/wallpaper.json` | Last wallpaper folder & saved locations |
| `~/.cache/hyprcontrol/thumbs/` | Wallpaper thumbnail cache |

---

## ◈ License

MIT © Abdullah Jalil — see [LICENSE](LICENSE)

---

<div align="center">
<sub>built on arch · themed for the desert · made for hyprland</sub>
</div>
