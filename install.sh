#!/usr/bin/env bash
# HyprControl installer
#
#   ./install.sh               install / update (deps + app)
#   ./install.sh --no-deps     skip pacman, just install the app files
#   ./install.sh --minimal     install required deps only (no optional extras)
#   ./install.sh --uninstall   remove the app (keeps your settings)
#   ./install.sh --purge       remove the app, settings and thumbnail cache
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/hyprcontrol"
BIN_DIR="$HOME/.local/bin"
LAUNCHER="$BIN_DIR/hyprcontrol"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
DESKTOP_FILE="$APPS_DIR/hyprcontrol.desktop"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/hyprcontrol"
CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}/hyprcontrol"

# Required to run at all
REQUIRED_PKGS=(
  python python-gobject python-flask
  gtk3 webkit2gtk-4.1
  networkmanager bluez bluez-utils
  hyprpaper
)
# Nice to have — each one unlocks a feature but nothing breaks without it
OPTIONAL_PKGS=(
  python-pillow   # fast cached wallpaper thumbnails
  zenity          # native folder / image picker in the Wallpaper panel
  wireplumber     # wpctl — audio device & volume control
  libpulse        # pactl — audio fallback
  xdg-utils       # "Open folder" in your file manager
)

# ── helpers ────────────────────────────────────────────────────
if [[ -t 1 ]]; then
  C_ACC=$'\e[38;2;212;145;74m'; C_ERR=$'\e[38;2;201;95;46m'
  C_DIM=$'\e[38;2;154;136;128m'; C_OK=$'\e[38;2;140;180;120m'; C_RST=$'\e[0m'
else
  C_ACC=""; C_ERR=""; C_DIM=""; C_OK=""; C_RST=""
fi
step() { echo "${C_ACC}→${C_RST} $*"; }
ok()   { echo "  ${C_OK}✓${C_RST} $*"; }
warn() { echo "  ${C_ERR}⚠${C_RST}  $*"; }
die()  { echo "${C_ERR}✗ $*${C_RST}" >&2; exit 1; }

banner() {
  echo "${C_ACC}╔══════════════════════════════════════╗"
  printf "║ %-36s ║\n" "$1"
  echo "╚══════════════════════════════════════╝${C_RST}"
  echo
}

usage() { sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'; exit 0; }

# ── args ───────────────────────────────────────────────────────
DO_DEPS=1; MINIMAL=0; ACTION=install
for arg in "$@"; do
  case "$arg" in
    --no-deps)   DO_DEPS=0 ;;
    --minimal)   MINIMAL=1 ;;
    --uninstall) ACTION=uninstall ;;
    --purge)     ACTION=purge ;;
    -h|--help)   usage ;;
    *)           die "Unknown option: $arg (see --help)" ;;
  esac
done

[[ $EUID -eq 0 ]] && die "Run as your normal user, not root — sudo is used only for pacman."

# ── uninstall ──────────────────────────────────────────────────
if [[ $ACTION != install ]]; then
  banner "HyprControl Uninstaller"
  pkill -f "$INSTALL_DIR/main.py" 2>/dev/null || true
  rm -rf "$INSTALL_DIR";  ok "Removed $INSTALL_DIR"
  rm -f  "$LAUNCHER";     ok "Removed $LAUNCHER"
  rm -f  "$DESKTOP_FILE"; ok "Removed desktop entry"
  if [[ $ACTION == purge ]]; then
    rm -rf "$CONFIG_DIR" "$CACHE_DIR"
    ok "Removed settings ($CONFIG_DIR) and cache ($CACHE_DIR)"
  else
    echo "  ${C_DIM}Settings kept in $CONFIG_DIR (use --purge to remove)${C_RST}"
  fi
  command -v update-desktop-database >/dev/null && update-desktop-database "$APPS_DIR" 2>/dev/null || true
  echo; echo "HyprControl uninstalled. System packages were left untouched."
  exit 0
fi

# ── install ────────────────────────────────────────────────────
banner "HyprControl Installer"

for f in main.py server.py backend ui; do
  [[ -e "$SCRIPT_DIR/$f" ]] || die "Missing '$f' — run install.sh from the hyprcontrol source folder."
done

if (( DO_DEPS )); then
  if command -v pacman >/dev/null; then
    step "Installing dependencies..."
    pkgs=("${REQUIRED_PKGS[@]}")
    (( MINIMAL )) || pkgs+=("${OPTIONAL_PKGS[@]}")
    sudo pacman -S --needed --noconfirm "${pkgs[@]}"
    ok "Dependencies installed"
  else
    warn "pacman not found — skipping dependency install."
    warn "Install the equivalents of: ${REQUIRED_PKGS[*]}"
  fi
else
  step "Skipping dependencies (--no-deps)"
fi

step "Installing app..."
# Stop a running instance so the new files are picked up on next launch
pkill -f "$INSTALL_DIR/main.py" 2>/dev/null && ok "Stopped running HyprControl" || true
rm -rf "$INSTALL_DIR"
mkdir -p "$INSTALL_DIR"
cp -r "$SCRIPT_DIR"/{main.py,server.py,backend,ui} "$INSTALL_DIR/"
[[ -f "$SCRIPT_DIR/LICENSE" ]] && cp "$SCRIPT_DIR/LICENSE" "$INSTALL_DIR/"
find "$INSTALL_DIR" -type d -name __pycache__ -prune -exec rm -rf {} +
mkdir -p "$CONFIG_DIR"
ok "Installed to $INSTALL_DIR"

step "Creating launcher..."
mkdir -p "$BIN_DIR"
cat > "$LAUNCHER" << LAUNCHER
#!/usr/bin/env bash
exec python3 "$INSTALL_DIR/main.py" "\$@"
LAUNCHER
chmod +x "$LAUNCHER"
ok "Launcher at $LAUNCHER"

step "Installing desktop entry..."
mkdir -p "$APPS_DIR"
cat > "$DESKTOP_FILE" << DESKTOP
[Desktop Entry]
Name=HyprControl
GenericName=Settings
Comment=Settings panel for Hyprland
Exec=$LAUNCHER
Icon=preferences-system
Terminal=false
Type=Application
Categories=Settings;System;
Keywords=settings;wifi;bluetooth;display;wallpaper;audio;theme;hyprland;
StartupWMClass=hyprcontrol
DESKTOP
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS_DIR" 2>/dev/null || true
ok "Desktop entry installed"

# ── post-install checks ────────────────────────────────────────
step "Checking system..."
if command -v systemctl >/dev/null && [[ -d /run/systemd/system ]]; then
  for svc in NetworkManager bluetooth; do
    if systemctl is-active --quiet "$svc" 2>/dev/null; then
      ok "$svc is running"
    else
      warn "$svc is not running — enable it with:  sudo systemctl enable --now $svc"
    fi
  done
fi
for tool in hyprctl hyprpaper; do
  command -v "$tool" >/dev/null || warn "'$tool' not found in PATH"
done
python3 -c "import PIL" 2>/dev/null || warn "Pillow not installed — wallpaper thumbnails load full images (slower)"
command -v zenity >/dev/null || command -v kdialog >/dev/null || command -v yad >/dev/null \
  || warn "No zenity/kdialog/yad — the Wallpaper panel falls back to a GTK file picker"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *)
    warn "$BIN_DIR is not in your PATH. Add this to your shell rc (~/.bashrc, ~/.zshrc, ...):"
    echo '       export PATH="$HOME/.local/bin:$PATH"'
    echo "     fish:  fish_add_path ~/.local/bin"
    ;;
esac

echo
banner "Installation done!"
echo "Run:  hyprcontrol"
echo
echo "Keybind — hyprland.conf:"
echo "  bind = SUPER, S, exec, hyprcontrol"
echo "Keybind — hyprland.lua (Hyprland 0.55+):"
echo '  hl.bind("SUPER + S", hl.dsp.exec_cmd("hyprcontrol"))'
echo
echo "${C_DIM}Update later with:  git pull && ./install.sh --no-deps${C_RST}"
