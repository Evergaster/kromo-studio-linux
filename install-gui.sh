#!/usr/bin/env bash
# Abre la interfaz gráfica del instalador (GTK4 y, si no está, zenity).
# También funciona sin clonar el repositorio:
#   curl -fsSL https://raw.githubusercontent.com/Evergaster/kromo-studio-linux/main/install-gui.sh | bash
set -euo pipefail

GH_REPO="Evergaster/kromo-studio-linux"
REF="${KROMO_REF:-main}"
SRC="${BASH_SOURCE:-$0}"
DIR="$(cd "$(dirname "$SRC")" 2>/dev/null && pwd || true)"
TMP_DIR=""

cleanup() {
  [[ -n "$TMP_DIR" ]] && rm -rf "$TMP_DIR"
}
trap cleanup EXIT

if [[ -z "$DIR" || ! -f "$DIR/gui/installer.py" || ! -f "$DIR/bridge/kromo_tablet_bridge.py" ]]; then
  command -v curl >/dev/null 2>&1 || { echo "Falta curl para descargar el instalador." >&2; exit 1; }
  command -v tar >/dev/null 2>&1 || { echo "Falta tar para extraer el instalador." >&2; exit 1; }
  TMP_DIR="$(mktemp -d)"
  echo "Descargando instalador..." >&2
  curl -fsSL "https://codeload.github.com/${GH_REPO}/tar.gz/refs/heads/${REF}" -o "$TMP_DIR/repo.tar.gz" \
    || { echo "No se pudo descargar el repositorio ${GH_REPO}." >&2; exit 1; }
  tar -xzf "$TMP_DIR/repo.tar.gz" -C "$TMP_DIR"
  DIR="$(find "$TMP_DIR" -mindepth 1 -maxdepth 1 -type d -name 'kromo-studio-linux-*' -print -quit)"
  [[ -n "$DIR" && -f "$DIR/gui/installer.py" && -f "$DIR/bridge/kromo_tablet_bridge.py" ]] \
    || { echo "El paquete descargado no contiene el instalador gráfico." >&2; exit 1; }
fi

if [[ -x /usr/bin/python3 ]] && /usr/bin/python3 -c 'import gi; gi.require_version("Gtk","4.0"); from gi.repository import Gtk' >/dev/null 2>&1; then
  /usr/bin/python3 "$DIR/gui/installer.py" "$@"
  exit $?
fi

if command -v zenity >/dev/null 2>&1; then
  bash "$DIR/gui/install-zenity.sh" "$@"
  exit $?
fi

echo "No se encontró GTK4 (PyGObject) ni zenity; usando instalador de terminal." >&2
bash "$DIR/install.sh" --cli "$@"
