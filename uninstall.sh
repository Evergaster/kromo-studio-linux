#!/usr/bin/env bash
# Desinstalador de Kromo Studio para Linux.
set -euo pipefail

BASE="${KROMO_BASE:-${XDG_DATA_HOME:-$HOME/.local/share}/kromo-studio-linux}"
PREFIX="$BASE/prefix"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/kromo-studio-linux"
BIN="$HOME/.local/bin/kromo-studio"
DESKTOP="$HOME/.local/share/applications/kromo-studio-linux.desktop"
ICON_DIR="$HOME/.local/share/icons/hicolor"

YES=0
[[ "${1:-}" == "-y" || "${1:-}" == "--yes" ]] && YES=1

echo "Esto desinstala Kromo Studio para Linux y borra:"
echo "  $BASE"
echo "  $CONFIG_DIR"
echo "  $BIN"
echo "  $DESKTOP"
echo "  iconos kromo-studio-linux en $ICON_DIR"
echo
echo "Tus proyectos de Kromo (si están fuera de esas rutas) NO se tocan."
if [[ "$YES" != 1 ]]; then
  read -r -p "¿Continuar? [s/N]: " ans
  [[ "${ans,,}" == "s" || "${ans,,}" == "si" || "${ans,,}" == "y" || "${ans,,}" == "yes" ]] || { echo "Cancelado."; exit 0; }
fi

# Detener el puente de tableta si está corriendo sobre este prefijo.
pkill -f "kromo_tablet_bridge.py.*--state $PREFIX/drive_c/kromo_tablet_state.bin" 2>/dev/null || true

# Cerrar procesos de Wine de este prefijo y borrar el prefijo.
if [[ -x "$BASE/GE-Proton11-20-x86_64/files/bin/wineserver" && -d "$PREFIX" ]]; then
  WINEPREFIX="$PREFIX" "$BASE/GE-Proton11-20-x86_64/files/bin/wineserver" -k >/dev/null 2>&1 || true
fi

rm -f "$BIN" "$DESKTOP"
rm -f "$ICON_DIR"/*/apps/kromo-studio-linux.png 2>/dev/null || true
rm -rf "$CONFIG_DIR"

case "$BASE" in
  "$HOME"/*|/home/*/.local/share/kromo-studio-linux|/home/*/.local/share/kromo-studio-linux/)
    rm -rf "$BASE"
    ;;
  *)
    echo "Ruta BASE inesperada: $BASE. No se borra por seguridad." >&2
    exit 1
    ;;
esac

echo "Desinstalación terminada."
