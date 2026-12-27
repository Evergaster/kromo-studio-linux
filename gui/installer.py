#!/usr/bin/env python3
"""Interfaz gráfica del instalador de Kromo Studio para Linux (GTK4)."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
from pathlib import Path

try:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Gsk", "4.0")
    gi.require_version("Graphene", "1.0")
    from gi.repository import Gio, GLib, Graphene, Gsk, Gtk
except Exception as exc:  # pragma: no cover
    print("Se requiere GTK4 con PyGObject para la interfaz gráfica.", file=sys.stderr)
    print(f"Detalle: {exc}", file=sys.stderr)
    sys.exit(1)

REPO_DIR = Path(__file__).resolve().parent.parent
INSTALL_SH = REPO_DIR / "install.sh"
ICON = REPO_DIR / "assets" / "icon-256.png"
BASE = Path(os.environ.get("KROMO_BASE", str(Path.home() / ".local/share/kromo-studio-linux")))
APP_EXE = BASE / "prefix/drive_c/KromoStudio/KromoStudio.exe"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def detect_exe() -> str:
    candidates: list[Path] = []
    for folder in (Path.home() / "Descargas", Path.home() / "Downloads",
                   Path.home() / "Escritorio", Path.home() / "Desktop"):
        if folder.is_dir():
            candidates.extend(folder.glob("KromoStudio-Setup-*.exe"))
    if not candidates:
        return ""
    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return str(candidates[0])


def otd_present() -> bool:
    for path in Path("/sys/class/input").glob("event*/device/name"):
        try:
            name = path.read_text(errors="ignore")
        except OSError:
            continue
        if "OpenTabletDriver" in name or "Virtual Artist Tablet" in name:
            return True
    return False


class InstallerApp(Gtk.Application):
    def __init__(self, screenshot_path: str | None = None) -> None:
        super().__init__(application_id="com.evergaster.KromoStudioInstaller")
        self.window: Gtk.ApplicationWindow | None = None
        self.installing = False
        self.screenshot_path = screenshot_path

    def do_activate(self) -> None:
        if self.window:
            self.window.present()
            return
        settings = Gtk.Settings.get_default()
        if settings:
            settings.set_property("gtk-application-prefer-dark-theme", True)

        self.window = Gtk.ApplicationWindow(application=self)
        self.window.set_title("Instalador de Kromo Studio para Linux")
        self.window.set_default_size(780, 650)
        self.window.set_resizable(True)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        root.set_margin_top(22)
        root.set_margin_bottom(18)
        root.set_margin_start(24)
        root.set_margin_end(24)
        self.window.set_child(root)

        # Encabezado
        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        if ICON.exists():
            pic = Gtk.Picture.new_for_filename(str(ICON))
            pic.set_content_fit(Gtk.ContentFit.CONTAIN)
            pic.set_size_request(82, 82)
            hero.append(pic)
        titles = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        title = Gtk.Label()
        title.set_markup('<span size="x-large" weight="800">Kromo Studio para Linux</span>')
        title.set_xalign(0)
        titles.append(title)
        subtitle = Gtk.Label(label="Instalador · Wine GE-Proton 11-20 · tableta OpenTabletDriver")
        subtitle.set_xalign(0)
        subtitle.add_css_class("dim-label")
        titles.append(subtitle)
        hero.append(titles)
        root.append(hero)

        # Selector del .exe
        exe_title = Gtk.Label()
        exe_title.set_markup('<span weight="700">Instalador de Kromo Studio (.exe)</span>')
        exe_title.set_xalign(0)
        root.append(exe_title)

        exe_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.exe_entry = Gtk.Entry()
        self.exe_entry.set_hexpand(True)
        self.exe_entry.set_placeholder_text("Ruta de KromoStudio-Setup-1.1.24.exe")
        exe_row.append(self.exe_entry)
        pick = Gtk.Button(label="Elegir .exe…")
        pick.connect("clicked", self.on_pick)
        exe_row.append(pick)
        root.append(exe_row)

        self.exe_hint = Gtk.Label()
        self.exe_hint.set_xalign(0)
        self.exe_hint.set_wrap(True)
        self.exe_hint.add_css_class("dim-label")
        root.append(self.exe_hint)

        # Renderizador
        render_title = Gtk.Label()
        render_title.set_markup('<span weight="700">Renderizador</span>')
        render_title.set_xalign(0)
        root.append(render_title)

        self.radio_vulkan = Gtk.CheckButton(label="Vulkan   —   recomendado para PC moderna")
        self.radio_opengl = Gtk.CheckButton(label="OpenGL   —   gráfica integrada sencilla / equipos antiguos")
        self.radio_opengl.set_group(self.radio_vulkan)
        self.radio_vulkan.set_active(True)
        root.append(self.radio_vulkan)
        root.append(self.radio_opengl)

        # Tableta
        self.tablet_check = Gtk.CheckButton(label="Activar puente de tableta (OpenTabletDriver en modo Artist)")
        self.tablet_check.set_active(otd_present())
        root.append(self.tablet_check)

        # Estado / controles
        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.spinner = Gtk.Spinner()
        controls.append(self.spinner)
        self.status = Gtk.Label(label="Listo para instalar")
        self.status.set_xalign(0)
        self.status.set_hexpand(True)
        self.status.add_css_class("dim-label")
        controls.append(self.status)
        self.open_btn = Gtk.Button(label="Abrir Kromo Studio")
        self.open_btn.set_visible(False)
        self.open_btn.connect("clicked", self.on_open)
        controls.append(self.open_btn)
        self.close_btn = Gtk.Button(label="Cerrar")
        self.close_btn.connect("clicked", lambda *_: self.window.close())
        controls.append(self.close_btn)
        self.install_btn = Gtk.Button(label="Instalar")
        self.install_btn.add_css_class("suggested-action")
        self.install_btn.connect("clicked", self.on_install)
        controls.append(self.install_btn)
        root.append(controls)

        # Registro
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_vexpand(True)
        scrolled.set_min_content_height(150)
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.log_view = Gtk.TextView()
        self.log_view.set_editable(False)
        self.log_view.set_cursor_visible(False)
        self.log_view.set_monospace(True)
        self.log_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.log_buffer = self.log_view.get_buffer()
        self.log_buffer.set_text("Aquí verás el progreso de la instalación.")
        scrolled.set_child(self.log_view)
        root.append(scrolled)

        self.window.present()
        self.update_hint()
        if self.screenshot_path:
            GLib.timeout_add(1200, self._capture_screenshot)

    def _capture_screenshot(self) -> bool:
        try:
            w, h = self.window.get_width(), self.window.get_height()
            paintable = Gtk.WidgetPaintable.new(self.window)
            snapshot = Gtk.Snapshot.new()
            paintable.snapshot(snapshot, w, h)
            node = snapshot.to_node()
            renderer = self.window.get_native().get_renderer()
            rect = Graphene.Rect().init(0, 0, w, h)
            texture = renderer.render_texture(node, rect)
            texture.save_to_png(self.screenshot_path)
            print(self.screenshot_path, flush=True)
        except Exception as exc:
            print(f"No se pudo capturar la vista previa: {exc}", file=sys.stderr)
        finally:
            self.window.close()
        return False

    def update_hint(self) -> None:
        installed = APP_EXE.exists()
        exe = detect_exe()
        if exe and not self.exe_entry.get_text().strip():
            self.exe_entry.set_text(exe)
        if installed:
            if self.exe_entry.get_text().strip():
                self.exe_hint.set_text("Kromo Studio ya está instalado. Dejar el .exe vacío cambia solo el renderizador; con .exe se reinstala.")
            else:
                self.exe_hint.set_text("Kromo Studio ya está instalado. Puedes cambiar el renderizador sin reinstalar.")
        else:
            self.exe_hint.set_text("Descarga el instalador oficial desde kromostudioapp.com y elígelo aquí.")

    def on_pick(self, _button: Gtk.Button) -> None:
        dialog = Gtk.FileDialog()
        dialog.set_title("Elegir instalador de Kromo Studio")
        f = Gtk.FileFilter()
        f.set_name("Instalador de Kromo Studio (*.exe)")
        f.add_pattern("*.exe")
        f.add_pattern("*.EXE")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(f)
        dialog.set_filters(filters)
        dialog.set_default_filter(f)
        current = self.exe_entry.get_text().strip()
        if current and Path(current).parent.is_dir():
            dialog.set_initial_folder(Gio.File.new_for_path(str(Path(current).parent)))
        dialog.open(self.window, None, self._file_chosen)

    def _file_chosen(self, dialog: Gtk.FileDialog, result) -> None:
        try:
            gfile = dialog.open_finish(result)
        except GLib.Error:
            return
        if gfile and gfile.get_path():
            self.exe_entry.set_text(gfile.get_path())

    def append_log(self, line: str) -> None:
        end = self.log_buffer.get_end_iter()
        text = self.log_buffer.get_text(self.log_buffer.get_start_iter(), end, True)
        prefix = "\n" if text and not text.endswith("\n") else ""
        self.log_buffer.insert(end, prefix + line)
        self.log_view.scroll_to_mark(self.log_buffer.get_insert(), 0.0, False, 0.0, 0.0)

    def on_install(self, _button: Gtk.Button) -> None:
        if self.installing:
            return
        exe = self.exe_entry.get_text().strip().strip('"').strip("'")
        if exe:
            exe = os.path.expanduser(exe)
        installed = APP_EXE.exists()
        if not exe and not installed:
            self.status.set_text("Elige primero el instalador .exe de Kromo Studio.")
            self.exe_entry.grab_focus()
            return
        if exe and not Path(exe).is_file():
            self.status.set_text("No existe el archivo .exe indicado.")
            self.exe_entry.grab_focus()
            return
        renderer = "vulkan" if self.radio_vulkan.get_active() else "opengl"
        args = ["bash", str(INSTALL_SH)]
        if exe:
            args += ["--exe", exe]
        args += ["--renderer", renderer]
        args += ["--tablet" if self.tablet_check.get_active() else "--no-tablet"]

        self.installing = True
        self.install_btn.set_sensitive(False)
        self.open_btn.set_visible(False)
        self.spinner.start()
        self.status.set_text("Instalando… esto puede tardar unos minutos.")
        self.log_buffer.set_text("")
        threading.Thread(target=self._worker, args=(args,), daemon=True).start()

    def _worker(self, args: list[str]) -> None:
        try:
            proc = subprocess.Popen(
                args, cwd=str(REPO_DIR), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1, env={**os.environ, "KROMO_INSTALLER_GUI": "1"},
            )
        except Exception as exc:
            GLib.idle_add(self._done, 1, f"No se pudo ejecutar install.sh: {exc}")
            return
        assert proc.stdout is not None
        for line in proc.stdout:
            GLib.idle_add(self._append, ANSI_RE.sub("", line.rstrip("\n")))
        rc = proc.wait()
        GLib.idle_add(self._done, rc, "")

    def _append(self, line: str) -> None:
        self.append_log(line)

    def _done(self, rc: int, note: str) -> None:
        self.installing = False
        self.spinner.stop()
        self.install_btn.set_sensitive(True)
        if rc == 0:
            self.status.set_text("Instalación completada. Ya puedes abrir Kromo Studio.")
            self.append_log("")
            self.append_log("==> Instalación completada.")
            self.open_btn.set_visible(True)
            self.install_btn.set_visible(False)
        else:
            self.status.set_text("La instalación terminó con errores.")
            if note:
                self.append_log(note)
            self.append_log(f"ERROR: código de salida {rc}")

    def on_open(self, _button: Gtk.Button) -> None:
        launcher = Path.home() / ".local/bin/kromo-studio"
        if not launcher.exists():
            self.status.set_text("No se encontró el lanzador ~/.local/bin/kromo-studio.")
            return
        try:
            subprocess.Popen([str(launcher)], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            self.status.set_text(f"No se pudo abrir Kromo Studio: {exc}")


def main() -> int:
    args = sys.argv[1:]
    screenshot_path = None
    if "--screenshot" in args:
        i = args.index("--screenshot")
        if i + 1 < len(args):
            screenshot_path = args[i + 1]
    app = InstallerApp(screenshot_path)
    return app.run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
