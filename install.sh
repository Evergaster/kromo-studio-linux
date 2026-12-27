#!/usr/bin/env bash
# Instalador de Kromo Studio para Linux (Wine GE-Proton + puente de tableta OTD).
# No redistribuye Kromo Studio: el usuario aporta el instalador oficial .exe.
set -euo pipefail

ORIG_ARGC=$#
FORCE_CLI=0
GH_REPO="Evergaster/kromo-studio-linux"
GE_VERSION="GE-Proton11-20"
GE_TARBALL="${GE_VERSION}-x86_64.tar.gz"
GE_URL="https://github.com/GloriousEggroll/proton-ge-custom/releases/download/${GE_VERSION}/${GE_TARBALL}"
GE_SHA512="8cc9094e25aebf227393b50ebcc4810758f45b39c7361031a063e0c4f91d718b38d1738abbadf52cfd5e0efa50bbaedb349e360b05c4d6ed7f493d5af1a08e0f"

BASE="${KROMO_BASE:-${XDG_DATA_HOME:-$HOME/.local/share}/kromo-studio-linux}"
PREFIX="$BASE/prefix"
WINE_DIR="$BASE/${GE_VERSION}-x86_64"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/kromo-studio-linux"
CONFIG="$CONFIG_DIR/config"
BIN_DIR="$HOME/.local/bin"

EXE=""
RENDERER=""
TABLET="auto"
REINSTALL=0
ASSUME_YES=0

usage() {
  cat <<'EOF'
Uso: ./install.sh [OPCIONES] [RUTA_AL_INSTALADOR.exe]

Opciones:
  --exe RUTA             Instalador oficial de Kromo Studio (.exe)
  --renderer vulkan      Usar Vulkan (recomendado para PC moderna)
  --renderer opengl      Usar OpenGL (gráfica integrada sencilla / equipos antiguos)
  --tablet               Activar el puente Wintab aunque OTD no esté corriendo ahora
  --no-tablet            No activar Wintab (usar entrada automática de Kromo)
  --reinstall            Reinstalar Kromo Studio aunque ya exista
  --cli                  Usar el instalador de terminal (no abrir la interfaz gráfica)
  -y, --yes              No preguntar confirmaciones
  -h, --help             Mostrar esta ayuda

Si ya está instalado, volver a ejecutar con --renderer cambia solo el renderizador.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --exe) EXE="${2:-}"; shift 2 ;;
    --exe=*) EXE="${1#*=}"; shift ;;
    --renderer) RENDERER="${2:-}"; shift 2 ;;
    --renderer=*) RENDERER="${1#*=}"; shift ;;
    --tablet) TABLET="yes"; shift ;;
    --no-tablet) TABLET="no"; shift ;;
    --reinstall) REINSTALL=1; shift ;;
    --cli) FORCE_CLI=1; shift ;;
    -y|--yes) ASSUME_YES=1; shift ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "Opción desconocida: $1" >&2; usage >&2; exit 2 ;;
    *) EXE="$1"; shift ;;
  esac
done

say()  { printf "\033[1;36m==>\033[0m %s\n" "$*"; }
warn() { printf "\033[1;33maviso:\033[0m %s\n" "$*" >&2; }
die()  { printf "\033[1;31merror:\033[0m %s\n" "$*" >&2; exit 1; }

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "Falta '$1'. Instálalo con el gestor de paquetes de tu distro."
}
need_cmd curl
need_cmd tar
need_cmd python3
need_cmd sha512sum
need_cmd grep
need_cmd find

ask_tty() {
  local prompt="$1" default="${2:-}" answer=""
  if [[ -r /dev/tty ]]; then
    read -r -p "$prompt" answer < /dev/tty || true
  elif [[ -t 0 ]]; then
    read -r -p "$prompt" answer || true
  fi
  printf '%s' "${answer:-$default}"
}

clean_path() {
  local p="$1"
  p="${p%\"}"; p="${p#\"}"; p="${p%\'}"; p="${p#\'}"
  p="${p#file://}"
  p="${p/#\~/$HOME}"
  printf '%s' "$p"
}

# --- Archivos del repositorio -------------------------------------------------
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd || true)"
LOCAL_REPO=0
[[ -n "${SCRIPT_DIR:-}" && -f "$SCRIPT_DIR/bridge/kromo_tablet_bridge.py" ]] && LOCAL_REPO=1
if [[ "$LOCAL_REPO" == 0 ]]; then
  say "Descargando archivos del repositorio..."
  need_cmd mktemp
  TMP_REPO="$(mktemp -d)"
  trap 'rm -rf "$TMP_REPO"' EXIT
  curl -fsSL "https://codeload.github.com/${GH_REPO}/tar.gz/refs/heads/main" -o "$TMP_REPO/repo.tar.gz" \
    || die "No se pudo descargar el repositorio ${GH_REPO}."
  tar -xzf "$TMP_REPO/repo.tar.gz" -C "$TMP_REPO"
  SCRIPT_DIR="$(find "$TMP_REPO" -mindepth 1 -maxdepth 1 -type d -name 'kromo-studio-linux-*' -print -quit)"
  [[ -n "$SCRIPT_DIR" && -f "$SCRIPT_DIR/bridge/kromo_tablet_bridge.py" ]] || die "El archivo descargado no contiene los archivos del repositorio."
fi

# Sin argumentos en una sesión gráfica: abrir la interfaz gráfica (si está disponible).
if [[ "$LOCAL_REPO" == 1 && "$ORIG_ARGC" -eq 0 && "$FORCE_CLI" -eq 0 && ( -n "${WAYLAND_DISPLAY:-}" || -n "${DISPLAY:-}" ) && -x "$SCRIPT_DIR/install-gui.sh" ]]; then
  exec "$SCRIPT_DIR/install-gui.sh"
fi

mkdir -p "$BASE" "$BASE/cache" "$BASE/bridge" "$BASE/assets" "$CONFIG_DIR" "$BIN_DIR"

# --- Detectar instalación existente -------------------------------------------
APP_DIR="$PREFIX/drive_c/KromoStudio"
INSTALLED=0
[[ -f "$APP_DIR/KromoStudio.exe" ]] && INSTALLED=1
OLD_RENDERER=""
[[ -f "$CONFIG" ]] && OLD_RENDERER="$(sed -n 's/^RENDERER="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' "$CONFIG" | head -n1)"

# --- Renderizador -------------------------------------------------------------
normalize_renderer() {
  case "${1,,}" in
    1|v|vk|vulkan) echo "vulkan" ;;
    2|g|gl|opengl) echo "opengl" ;;
    *) return 1 ;;
  esac
}

if [[ -n "$RENDERER" ]]; then
  RENDERER="$(normalize_renderer "$RENDERER")" || die "Renderizador no válido: usa 'vulkan' u 'opengl'."
elif [[ "$INSTALLED" == 1 && -n "$OLD_RENDERER" ]]; then
  RENDERER="$OLD_RENDERER"
else
  echo
  echo "Elige el renderizador:"
  echo "  1) Vulkan   (recomendado para PC moderna)"
  echo "  2) OpenGL   (gráfica integrada sencilla / equipos antiguos)"
  while true; do
    ans="$(ask_tty 'Opción [1]: ' 1)"
    if RENDERER="$(normalize_renderer "$ans")"; then break; fi
    echo "Opción no válida. Escribe 1 o 2."
  done
fi

# --- Ruta del instalador .exe -------------------------------------------------
if [[ "$INSTALLED" == 0 || "$REINSTALL" == 1 ]]; then
  if [[ -z "$EXE" ]]; then
    echo
    EXE="$(ask_tty 'Ruta del instalador de Kromo Studio (.exe): ' '')"
  fi
  EXE="$(clean_path "$EXE")"
  [[ -n "$EXE" ]] || die "No indicaste la ruta del instalador .exe."
  [[ -f "$EXE" ]] || die "No existe el archivo: $EXE"
  EXE="$(cd "$(dirname "$EXE")" && pwd)/$(basename "$EXE")"
else
  say "Kromo Studio ya está instalado en $APP_DIR; se omite la reinstalación (usa --reinstall para forzarla)."
fi

# --- Descargar GE-Proton ------------------------------------------------------
WINE="$WINE_DIR/files/bin/wine"
if [[ ! -x "$WINE" ]]; then
  GE_TAR="$BASE/cache/$GE_TARBALL"
  if [[ -n "${KROMO_GE_TARBALL:-}" && -f "${KROMO_GE_TARBALL}" ]]; then
    GE_TAR="$KROMO_GE_TARBALL"
  elif [[ ! -f "$GE_TAR" ]]; then
    say "Descargando ${GE_VERSION} (unos 572 MB)..."
    if [[ "${KROMO_INSTALLER_GUI:-0}" == "1" ]]; then
      curl -L --fail --retry 3 -C - --silent --show-error -o "$GE_TAR.part" "$GE_URL"
    else
      curl -L --fail --retry 3 -C - --progress-bar -o "$GE_TAR.part" "$GE_URL"
    fi
    mv -f "$GE_TAR.part" "$GE_TAR"
  fi
  say "Verificando integridad de ${GE_VERSION}..."
  ACTUAL_SHA="$(sha512sum "$GE_TAR" | awk '{print $1}')"
  if [[ "$ACTUAL_SHA" != "$GE_SHA512" ]]; then
    rm -f "$GE_TAR"
    die "El SHA512 de ${GE_TARBALL} no coincide. Se borró el archivo descargado; vuelve a intentarlo."
  fi
  say "Extrayendo ${GE_VERSION}..."
  tar -xzf "$GE_TAR" -C "$BASE"
  [[ -x "$WINE" ]] || die "No se encontró ${WINE} después de extraer."
else
  say "${GE_VERSION} ya está descargado en $WINE_DIR."
fi

# --- Prefijo Wine + instalación silenciosa de Kromo Studio -------------------
export WINEPREFIX="$PREFIX"
export WINEARCH=win64
export WINEDLLOVERRIDES="mscoree,mshtml="
export WINEDEBUG="${WINEDEBUG:--all}"

if [[ ! -f "$PREFIX/system.reg" ]]; then
  say "Creando prefijo Wine..."
  "$WINE" wineboot -u >/dev/null 2>&1 || true
  "$WINE_DIR/files/bin/wineserver" -w >/dev/null 2>&1 || true
fi

# GE-Proton necesita las DLL de vkd3d en System32 al ejecutar wine directamente.
if [[ -d "$WINE_DIR/files/lib/vkd3d/x86_64-windows" ]]; then
  cp -f "$WINE_DIR/files/lib/vkd3d/x86_64-windows/"*.dll "$PREFIX/drive_c/windows/system32/"
fi

# El driver Wayland de GE-Proton usa decoración del servidor (sin barra azul de Windows).
# OpenGL debe ir por X11 (XWayland) para usar la GPU integrada con aceleración real.
if [[ "$RENDERER" == "vulkan" && -n "${WAYLAND_DISPLAY:-}" ]]; then
  GRAPHICS="wayland"
else
  GRAPHICS="x11"
fi
"$WINE" reg add 'HKCU\Software\Wine\Drivers' /v Graphics /t REG_SZ /d "$GRAPHICS" /f >/dev/null 2>&1 || true

if [[ "$INSTALLED" == 0 || "$REINSTALL" == 1 ]]; then
  say "Instalando Kromo Studio dentro del prefijo (silencioso)..."
  "$WINE" "$EXE" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /NOICONS '/DIR=C:\KromoStudio' >/dev/null 2>&1 || true
  if [[ ! -f "$APP_DIR/KromoStudio.exe" ]]; then
    die "La instalación no dejó $APP_DIR/KromoStudio.exe. Comprueba que el .exe sea el instalador oficial de Kromo Studio."
  fi
fi

# --- Puente de tableta / wintab32.dll ----------------------------------------
say "Instalando puente de tableta (OpenTabletDriver -> wintab32)..."
cp -f "$SCRIPT_DIR/bridge/kromo_tablet_bridge.py" "$BASE/bridge/kromo_tablet_bridge.py"
cp -f "$SCRIPT_DIR/assets/wintab32.dll" "$BASE/bridge/wintab32.dll"
cp -f "$SCRIPT_DIR/assets/wintab32.dll" "$PREFIX/drive_c/windows/system32/wintab32.dll"
chmod +x "$BASE/bridge/kromo_tablet_bridge.py" 2>/dev/null || true

# --- Preferencias iniciales de Kromo ------------------------------------------
PREF_USER=""
for d in "$PREFIX"/drive_c/users/*; do
  if [[ -d "$d/AppData" ]]; then PREF_USER="$d"; break; fi
done
if [[ -z "$PREF_USER" ]]; then
  PREF_USER="$PREFIX/drive_c/users/steamuser"
fi
KROMO_DATA="$PREF_USER/AppData/Local/KromoStudio/Kromo Studio"
mkdir -p "$KROMO_DATA"

TABLET_MODE="Auto"
if [[ "$TABLET" == "yes" ]]; then
  TABLET_MODE="Wintab"
elif [[ "$TABLET" == "auto" ]]; then
  if compgen -G "/sys/class/input/event*/device/name" >/dev/null; then
    if grep -q -E "OpenTabletDriver|Virtual Artist Tablet" /sys/class/input/event*/device/name 2>/dev/null; then
      TABLET_MODE="Wintab"
    fi
  fi
fi

if [[ ! -f "$KROMO_DATA/user_preferences.ini" ]]; then
  printf '[General]\r\ntablet_input_mode_migrated_v2=true\r\ntablet_input_mode=%s\r\ndesktop_welcome_completed=true\r\ndesktop_tour_completed=true\r\nrender_engine=auto\r\ngpu_acceleration=true\r\n' "$TABLET_MODE" > "$KROMO_DATA/user_preferences.ini"
elif [[ "$TABLET" == "yes" ]]; then
  if grep -q '^tablet_input_mode=' "$KROMO_DATA/user_preferences.ini"; then
    sed -i 's/^tablet_input_mode=.*/tablet_input_mode=Wintab/' "$KROMO_DATA/user_preferences.ini"
  else
    printf 'tablet_input_mode=Wintab\r\n' >> "$KROMO_DATA/user_preferences.ini"
  fi
  TABLET_MODE="Wintab"
fi
rm -f "$KROMO_DATA/studio.instance.lock" "$KROMO_DATA"/session_*.lock 2>/dev/null || true

# --- Configuración, lanzador e iconos -----------------------------------------
cat > "$CONFIG" <<EOF
# Configuración de Kromo Studio para Linux (generada por install.sh)
BASE="$BASE"
RENDERER="$RENDERER"
GRAPHICS="$GRAPHICS"
EOF

install -m 0755 "$SCRIPT_DIR/scripts/kromo-studio" "$BIN_DIR/kromo-studio"

ICON_ROOT="$HOME/.local/share/icons/hicolor"
for size in 512 256 128 64 32; do
  if [[ -f "$SCRIPT_DIR/assets/icon-${size}.png" ]]; then
    install -Dm 0644 "$SCRIPT_DIR/assets/icon-${size}.png" "$ICON_ROOT/${size}x${size}/apps/kromo-studio-linux.png"
  fi
done
cp -f "$SCRIPT_DIR/assets/icon-512.png" "$BASE/assets/icon.png" 2>/dev/null || true

DESKTOP_DIR="$HOME/.local/share/applications"
mkdir -p "$DESKTOP_DIR"
cat > "$DESKTOP_DIR/kromo-studio-linux.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=Kromo Studio
Name[es]=Kromo Studio
Comment=Kromo Studio en Linux (Wine GE-Proton + tableta OTD)
Exec=$BIN_DIR/kromo-studio %F
Icon=kromo-studio-linux
Terminal=false
Categories=Graphics;2DGraphics;VectorGraphics;
StartupNotify=true
StartupWMClass=kromostudio.exe
EOF

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$DESKTOP_DIR" >/dev/null 2>&1 || true

echo
say "Instalación completada."
echo "  Renderizador : $RENDERER $([[ "$RENDERER" == vulkan ]] && echo '(recomendado para PC moderna)' || echo '(OpenGL / gráfica integrada)')"
echo "  Driver Wine  : $GRAPHICS"
echo "  Tableta      : $TABLET_MODE"
echo "  Aplicación   : $APP_DIR/KromoStudio.exe"
echo "  Lanzador     : $BIN_DIR/kromo-studio"
echo "  Config       : $CONFIG"
echo
echo "Lanza Kromo Studio con:"
echo "  kromo-studio"
echo
if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
  echo "Nota: $BIN_DIR no está en tu PATH. Agrégalo o ejecuta $BIN_DIR/kromo-studio."
fi
[[ "$RENDERER" == "opengl" ]] && echo "Nota: OpenGL usa X11/XWayland. Si usas Umbriel, Vulkan evita además un bug de portapapeles de Umbriel."
[[ "$TABLET" == "no" ]] && echo "Nota: para activar la presión de tableta luego: ./install.sh --tablet --renderer $RENDERER"
echo
