#!/usr/bin/env bash
# Interfaz gráfica de respaldo usando zenity (GNOME y derivados sin PyGObject).
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
INSTALL_SH="$DIR/install.sh"
APP_EXE="$HOME/.local/share/kromo-studio-linux/prefix/drive_c/KromoStudio/KromoStudio.exe"

EXE=""
if [[ ! -f "$APP_EXE" ]]; then
  EXE="$(zenity --file-selection --title="Elegir KromoStudio-Setup-*.exe" \
    --filename="$HOME/Descargas/" --file-filter="Instalador de Kromo Studio (*.exe) | *.exe" 2>/dev/null || true)"
  [[ -n "$EXE" ]] || exit 0
fi

RENDERER="$(zenity --list --radiolist --width=520 --height=220 \
  --title="Renderizador de Kromo Studio" \
  --text="Elige el renderizador:" \
  --column="" --column="Opción" --column="Detalle" \
  --print-column=2 \
  TRUE "Vulkan" "recomendado para PC moderna" \
  FALSE "OpenGL" "gráfica integrada sencilla / equipos antiguos" 2>/dev/null || true)"
[[ -n "$RENDERER" ]] || exit 0
case "${RENDERER,,}" in
  *vulkan*) RENDERER="vulkan" ;;
  *opengl*) RENDERER="opengl" ;;
  *) RENDERER="vulkan" ;;
esac

ARGS=(--renderer "$RENDERER")
[[ -n "$EXE" ]] && ARGS+=(--exe "$EXE")

if grep -q -E "OpenTabletDriver|Virtual Artist Tablet" /sys/class/input/event*/device/name 2>/dev/null; then
  if zenity --question --title="Tableta" --text="¿Activar el puente de tableta (OpenTabletDriver en modo Artist)?" \
      --ok-label="Sí" --cancel-label="No" 2>/dev/null; then
    ARGS+=(--tablet)
  else
    ARGS+=(--no-tablet)
  fi
fi

LOG="$(mktemp)"
set +e
bash "$INSTALL_SH" "${ARGS[@]}" 2>&1 | tee "$LOG" | \
  zenity --progress --pulsate --auto-close --title="Instalando Kromo Studio" \
    --text="Instalando Kromo Studio en Linux… esto puede tardar unos minutos." \
    --width=460 2>/dev/null
RC=${PIPESTATUS[0]}
set -e

if [[ "$RC" -eq 0 ]]; then
  if zenity --question --title="Instalación completada" \
      --text="Kromo Studio se instaló correctamente.\n¿Quieres abrirlo ahora?" \
      --ok-label="Abrir Kromo Studio" --cancel-label="Cerrar" 2>/dev/null; then
    if [[ -x "$HOME/.local/bin/kromo-studio" ]]; then
      setsid "$HOME/.local/bin/kromo-studio" >/dev/null 2>&1 &
    fi
  fi
else
  zenity --text-info --title="Error al instalar Kromo Studio" --filename="$LOG" \
    --width=720 --height=420 2>/dev/null || true
fi
rm -f "$LOG"
