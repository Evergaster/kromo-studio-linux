#!/usr/bin/env bash
# Abre la interfaz gráfica del instalador (GTK4 y, si no está, zenity).
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -x /usr/bin/python3 ]] && /usr/bin/python3 -c 'import gi; gi.require_version("Gtk","4.0"); from gi.repository import Gtk' >/dev/null 2>&1; then
  exec /usr/bin/python3 "$DIR/gui/installer.py" "$@"
fi

if command -v zenity >/dev/null 2>&1; then
  exec bash "$DIR/gui/install-zenity.sh" "$@"
fi

echo "No se encontró GTK4 (PyGObject) ni zenity; usando instalador de terminal." >&2
exec bash "$DIR/install.sh" --cli "$@"
