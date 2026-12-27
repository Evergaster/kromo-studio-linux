#!/usr/bin/env python3
"""Interfaz gráfica del instalador de Kromo Studio para Linux (GTK4)."""
from __future__ import annotations

import os
import re
import signal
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
REPO_URL = "https://github.com/Evergaster/kromo-studio-linux"
WEB_URL = "https://kromostudioapp.com/"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

CSS = """
window { background-color: #0a0a0c; color: #f4f4f7; }
button { background-image: none; box-shadow: none; text-shadow: none; }
.hero-title { font-size: 30px; font-weight: 600; color: #f4f4f7; }
.page-title { font-size: 26px; font-weight: 600; color: #f4f4f7; }
.step-label { font-size: 12px; font-weight: 600; color: #8b8b9a; }
.field-label { font-size: 12px; font-weight: 600; color: #b0b0be; }
.hint { font-size: 12px; color: #9696a5; }
.option-title { font-size: 14px; font-weight: 600; color: #f4f4f7; }
.option-sub { font-size: 12px; color: #8f8f9e; }
checkbutton.option-card { background-color: #141417; border: 1px solid #26262d; border-radius: 12px; padding: 12px 14px; }
checkbutton.option-card:checked { border-color: #6366f1; background-color: #15162a; }
checkbutton.option-card:disabled { opacity: 0.86; }
checkbutton.option-tile { background-color: #141417; border: 1px solid #26262d; border-radius: 12px; padding: 14px 16px; }
checkbutton.option-tile:hover { background-color: #16161b; border-color: #3c3c4a; }
checkbutton.option-tile:checked { background-color: #15162a; border-color: #6366f1; }
checkbutton.option-tile:checked:hover { border-color: #7a7df7; }
checkbutton.option-tile check { min-width: 18px; min-height: 18px; margin-right: 12px; border: 1px solid #3a3a46; border-radius: 999px; background-image: none; background-color: #0f0f14; box-shadow: none; }
checkbutton.option-tile:checked check { border-color: #6366f1; background-color: #6366f1; color: #ffffff; }
.primary-btn { background-color: #6366f1; color: #ffffff; border: none; border-radius: 10px; padding: 10px 20px; font-weight: 600; min-height: 24px; }
.primary-btn:hover { background-color: #7275f5; }
.primary-btn:disabled { background-color: #2b2b38; color: #777786; }
.secondary-btn { background-color: transparent; color: #e9e9f1; border: 1px solid #2c2c35; border-radius: 10px; padding: 10px 20px; font-weight: 600; min-height: 24px; }
.secondary-btn:hover { background-color: #15151a; border-color: #3b3b47; }
.ghost-btn { background-color: transparent; border: none; color: #a5a5b4; padding: 8px 12px; border-radius: 8px; font-weight: 600; }
.ghost-btn:hover { color: #f4f4f7; background-color: #141417; }
.link-btn { background-color: transparent; border: none; color: #858594; padding: 4px 8px; font-size: 12px; }
.link-btn:hover { color: #f4f4f7; }
.footer-btn { background-color: transparent; border: 1px solid #272730; color: #adadbc; padding: 6px 12px; font-size: 12px; border-radius: 8px; }
.footer-btn:hover { color: #f4f4f7; background-color: #141417; border-color: #3a3a46; }
entry { background-color: #111115; color: #f4f4f7; border: 1px solid #2a2a33; border-radius: 9px; padding: 10px 12px; }
entry:focus { border-color: #6366f1; }
entry:disabled { color: #9292a1; }
.readonly-entry { color: #9292a1; }
.kromo-progress { min-height: 8px; }
progressbar trough { background-color: #1c1c23; border-radius: 999px; min-height: 8px; }
progressbar progress { background-color: #6366f1; border-radius: 999px; min-height: 8px; }
.log-view { background-color: #101014; color: #a3a3b2; border: 1px solid #22222a; border-radius: 9px; }
expander label { color: #8f8f9e; font-size: 12px; }
"""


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
    def __init__(self, screenshot_path: str | None = None, preview_screen: str | None = None) -> None:
        super().__init__(application_id="com.evergaster.KromoStudioInstaller")
        self.window: Gtk.ApplicationWindow | None = None
        self.stack: Gtk.Stack | None = None
        self.screenshot_path = screenshot_path
        self.preview_screen = preview_screen
        self.installing = False
        self.cancelled = False
        self.proc: subprocess.Popen[str] | None = None

    # ---------- construcción ----------
    def do_activate(self) -> None:
        if self.window:
            self.window.present()
            return
        settings = Gtk.Settings.get_default()
        if settings:
            settings.set_property("gtk-application-prefer-dark-theme", True)

        self.window = Gtk.ApplicationWindow(application=self)
        self.window.set_title("Instalador de Kromo Studio para Linux")
        self.window.set_default_size(780, 600)
        self.window.set_resizable(False)

        provider = Gtk.CssProvider()
        if hasattr(provider, "load_from_string"):
            provider.load_from_string(CSS)
        else:
            provider.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_display(
            self.window.get_display(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        root.set_hexpand(True)
        root.set_vexpand(True)
        self.window.set_child(root)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(150)
        self.stack.set_vexpand(True)
        self.stack.set_hexpand(True)
        root.append(self.stack)

        self.stack.add_named(self._build_welcome(), "welcome")
        self.stack.add_named(self._build_step1(), "step1")
        self.stack.add_named(self._build_step2(), "step2")
        self.stack.add_named(self._build_step3(), "step3")

        root.append(self._build_footer())
        self.window.present()
        self._update_exe_hint()

        if self.screenshot_path:
            if self.preview_screen in ("step1", "step2"):
                self._show(self.preview_screen)
            elif self.preview_screen == "step3":
                self._show("step3")
                self._set_progress(0.64, "Instalando Kromo Studio…")
                self.step3_title.set_text("Instalando…")
                self.cancel_btn.set_visible(True)
                self.close_btn2.set_visible(False)
                self.open_btn.set_visible(False)
                self.retry_btn.set_visible(False)
            GLib.timeout_add(1400, self._capture_screenshot)

    def _build_footer(self) -> Gtk.Widget:
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        footer.set_margin_start(24)
        footer.set_margin_end(24)
        footer.set_margin_bottom(12)
        repo = Gtk.Button(label="Repositorio")
        repo.add_css_class("footer-btn")
        repo.set_tooltip_text(REPO_URL)
        repo.connect("clicked", lambda *_: self._open_uri(REPO_URL))
        web = Gtk.Button(label="Kromo Studio oficial")
        web.add_css_class("footer-btn")
        web.set_tooltip_text(WEB_URL)
        web.connect("clicked", lambda *_: self._open_uri(WEB_URL))
        footer.append(repo)
        footer.append(web)
        return footer

    def _build_welcome(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        page.set_margin_start(32)
        page.set_margin_end(32)
        page.set_margin_bottom(8)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0,
                          halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        content.set_vexpand(True)

        if ICON.exists():
            pic = Gtk.Picture.new_for_filename(str(ICON))
            pic.set_content_fit(Gtk.ContentFit.CONTAIN)
            pic.set_size_request(112, 112)
            pic.set_halign(Gtk.Align.CENTER)
            content.append(pic)

        title = Gtk.Label(label="Instalar Kromo Studio")
        title.add_css_class("hero-title")
        title.set_margin_top(20)
        title.set_halign(Gtk.Align.CENTER)
        content.append(title)

        primary = Gtk.Button(label="Instalación recomendada")
        primary.add_css_class("primary-btn")
        primary.set_size_request(320, -1)
        primary.set_margin_top(32)
        primary.set_halign(Gtk.Align.CENTER)
        primary.connect("clicked", self._on_recommended_welcome)
        content.append(primary)

        secondary = Gtk.Button(label="Personalizar")
        secondary.add_css_class("secondary-btn")
        secondary.set_size_request(320, -1)
        secondary.set_margin_top(12)
        secondary.set_halign(Gtk.Align.CENTER)
        secondary.connect("clicked", lambda *_: self._show("step1"))
        content.append(secondary)

        page.append(content)
        return page

    def _option_card(self, title_text: str, sub_text: str = "") -> tuple[Gtk.CheckButton, Gtk.Label, Gtk.Label]:
        cb = Gtk.CheckButton()
        cb.add_css_class("option-card")
        cb.set_hexpand(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title = Gtk.Label(label=title_text)
        title.add_css_class("option-title")
        title.set_xalign(0)
        title.set_wrap(True)
        box.append(title)
        sub = Gtk.Label(label=sub_text)
        sub.add_css_class("option-sub")
        sub.set_xalign(0)
        sub.set_wrap(True)
        if sub_text:
            box.append(sub)
        cb.set_child(box)
        return cb, title, sub

    def _option_tile(self, title_text: str, sub_text: str) -> Gtk.CheckButton:
        tile = Gtk.CheckButton()
        tile.add_css_class("option-tile")
        tile.set_hexpand(True)
        tile.set_size_request(-1, 88)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_valign(Gtk.Align.CENTER)
        title = Gtk.Label(label=title_text)
        title.add_css_class("option-title")
        title.set_xalign(0)
        sub = Gtk.Label(label=sub_text)
        sub.add_css_class("option-sub")
        sub.set_xalign(0)
        sub.set_wrap(True)
        box.append(title)
        box.append(sub)
        tile.set_child(box)
        return tile

    def _build_step1(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.set_margin_start(32)
        page.set_margin_end(32)
        page.set_margin_top(24)

        step = Gtk.Label(label="Paso 1 de 3")
        step.add_css_class("step-label")
        step.set_xalign(0)
        page.append(step)

        title = Gtk.Label(label="¿Qué quieres instalar?")
        title.add_css_class("page-title")
        title.set_xalign(0)
        page.append(title)

        cards = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        cards.set_margin_top(8)

        app_cb, _, _ = self._option_card("Kromo Studio")
        app_cb.set_active(True)
        app_cb.set_sensitive(False)
        cards.append(app_cb)

        self.tablet_check, _, _ = self._option_card("Puente de tableta", "OpenTabletDriver")
        self.tablet_check.set_active(otd_present())
        cards.append(self.tablet_check)

        launcher_cb, _, _ = self._option_card("Lanzador y menú", "Comando kromo-studio")
        launcher_cb.set_active(True)
        launcher_cb.set_sensitive(False)
        cards.append(launcher_cb)
        page.append(cards)

        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        page.append(spacer)

        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        recommended = Gtk.Button(label="Usar recomendado")
        recommended.add_css_class("ghost-btn")
        recommended.connect("clicked", self._on_recommended_step1)
        nav.append(recommended)
        nav.append(Gtk.Box(hexpand=True))
        back = Gtk.Button(label="Atrás")
        back.add_css_class("secondary-btn")
        back.connect("clicked", lambda *_: self._show("welcome"))
        nav.append(back)
        nxt = Gtk.Button(label="Siguiente")
        nxt.add_css_class("primary-btn")
        nxt.connect("clicked", lambda *_: self._show("step2"))
        nav.append(nxt)
        page.append(nav)
        return page

    def _build_step2(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        page.set_margin_start(32)
        page.set_margin_end(32)
        page.set_margin_top(24)

        step = Gtk.Label(label="Paso 2 de 3")
        step.add_css_class("step-label")
        step.set_xalign(0)
        page.append(step)

        title = Gtk.Label(label="Configuración")
        title.add_css_class("page-title")
        title.set_xalign(0)
        page.append(title)

        exe_label = Gtk.Label(label="Instalador de Kromo Studio (.exe)")
        exe_label.add_css_class("field-label")
        exe_label.set_xalign(0)
        exe_label.set_margin_top(10)
        page.append(exe_label)

        exe_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.exe_entry = Gtk.Entry()
        self.exe_entry.set_hexpand(True)
        self.exe_entry.set_placeholder_text("Ruta de KromoStudio-Setup-1.1.24.exe")
        self.exe_entry.connect("changed", lambda *_: self._update_exe_hint())
        exe_row.append(self.exe_entry)
        pick = Gtk.Button(label="Elegir .exe…")
        pick.add_css_class("secondary-btn")
        pick.connect("clicked", self._on_pick)
        exe_row.append(pick)
        page.append(exe_row)

        self.exe_hint = Gtk.Label()
        self.exe_hint.add_css_class("hint")
        self.exe_hint.set_xalign(0)
        self.exe_hint.set_wrap(True)
        page.append(self.exe_hint)

        render_label = Gtk.Label(label="Renderizador")
        render_label.add_css_class("field-label")
        render_label.set_xalign(0)
        render_label.set_margin_top(8)
        page.append(render_label)

        render_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.radio_vulkan = self._option_tile("Vulkan", "Recomendado para PC moderna")
        self.radio_opengl = self._option_tile("OpenGL", "Gráfica integrada sencilla / equipos antiguos")
        self.radio_opengl.set_group(self.radio_vulkan)
        self.radio_vulkan.set_active(True)
        render_box.append(self.radio_vulkan)
        render_box.append(self.radio_opengl)
        page.append(render_box)

        folder_label = Gtk.Label(label="Carpeta de instalación")
        folder_label.add_css_class("field-label")
        folder_label.set_xalign(0)
        folder_label.set_margin_top(8)
        page.append(folder_label)
        folder_entry = Gtk.Entry()
        folder_entry.set_text("~/.local/share/kromo-studio-linux")
        folder_entry.set_editable(False)
        folder_entry.set_can_focus(False)
        folder_entry.add_css_class("readonly-entry")
        page.append(folder_entry)

        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        page.append(spacer)

        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        recommended = Gtk.Button(label="Usar recomendado")
        recommended.add_css_class("ghost-btn")
        recommended.connect("clicked", self._on_recommended_step2)
        nav.append(recommended)
        nav.append(Gtk.Box(hexpand=True))
        back = Gtk.Button(label="Atrás")
        back.add_css_class("secondary-btn")
        back.connect("clicked", lambda *_: self._show("step1"))
        nav.append(back)
        self.install_btn = Gtk.Button(label="Instalar")
        self.install_btn.add_css_class("primary-btn")
        self.install_btn.connect("clicked", lambda *_: self._start_install())
        nav.append(self.install_btn)
        page.append(nav)
        return page

    def _build_step3(self) -> Gtk.Widget:
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        page.set_margin_start(32)
        page.set_margin_end(32)
        page.set_margin_top(24)

        step = Gtk.Label(label="Paso 3 de 3")
        step.add_css_class("step-label")
        step.set_xalign(0)
        page.append(step)

        self.step3_title = Gtk.Label(label="Instalando…")
        self.step3_title.add_css_class("page-title")
        self.step3_title.set_xalign(0)
        page.append(self.step3_title)

        self.progress = Gtk.ProgressBar()
        self.progress.add_css_class("kromo-progress")
        self.progress.set_margin_top(16)
        page.append(self.progress)

        info = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.progress_status = Gtk.Label(label="Preparando instalación…")
        self.progress_status.add_css_class("hint")
        self.progress_status.set_xalign(0)
        self.progress_status.set_hexpand(True)
        info.append(self.progress_status)
        self.progress_percent = Gtk.Label(label="0 %")
        self.progress_percent.add_css_class("hint")
        self.progress_percent.set_xalign(1)
        info.append(self.progress_percent)
        page.append(info)

        self.details_expander = Gtk.Expander(label="Ver detalles")
        self.details_expander.set_margin_top(10)
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        scrolled.set_min_content_height(130)
        self.log_view = Gtk.TextView()
        self.log_view.add_css_class("log-view")
        self.log_view.set_editable(False)
        self.log_view.set_cursor_visible(False)
        self.log_view.set_monospace(True)
        self.log_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.log_buffer = self.log_view.get_buffer()
        scrolled.set_child(self.log_view)
        self.details_expander.set_child(scrolled)
        page.append(self.details_expander)

        spacer = Gtk.Box()
        spacer.set_vexpand(True)
        page.append(spacer)

        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        nav.append(Gtk.Box(hexpand=True))
        self.cancel_btn = Gtk.Button(label="Cancelar")
        self.cancel_btn.add_css_class("secondary-btn")
        self.cancel_btn.connect("clicked", lambda *_: self._cancel())
        nav.append(self.cancel_btn)
        self.close_btn2 = Gtk.Button(label="Cerrar")
        self.close_btn2.add_css_class("secondary-btn")
        self.close_btn2.connect("clicked", lambda *_: self.window.close())
        nav.append(self.close_btn2)
        self.retry_btn = Gtk.Button(label="Reintentar")
        self.retry_btn.add_css_class("primary-btn")
        self.retry_btn.connect("clicked", lambda *_: self._show("step2"))
        nav.append(self.retry_btn)
        self.open_btn = Gtk.Button(label="Abrir Kromo Studio")
        self.open_btn.add_css_class("primary-btn")
        self.open_btn.connect("clicked", self._on_open)
        nav.append(self.open_btn)
        page.append(nav)
        return page

    # ---------- navegación y estado ----------
    def _show(self, name: str) -> None:
        if self.stack:
            self.stack.set_visible_child_name(name)

    def _open_uri(self, uri: str) -> None:
        try:
            Gtk.UriLauncher.new(uri).launch(self.window, None, None, None)
        except Exception:
            subprocess.Popen(["xdg-open", uri], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _update_exe_hint(self) -> None:
        if not hasattr(self, "exe_hint"):
            return
        installed = APP_EXE.exists()
        exe = detect_exe()
        if not installed and not self.exe_entry.get_text().strip() and exe:
            self.exe_entry.set_text(exe)
            self.exe_entry.select_region(0, 0)
        if installed:
            self.exe_hint.set_text("Kromo Studio ya está instalado.")
        else:
            self.exe_hint.set_text("Instalador oficial en kromostudioapp.com")

    def _apply_defaults(self) -> None:
        self.radio_vulkan.set_active(True)
        self.tablet_check.set_active(otd_present())
        if not APP_EXE.exists() and not self.exe_entry.get_text().strip():
            exe = detect_exe()
            if exe:
                self.exe_entry.set_text(exe)
                self.exe_entry.select_region(0, 0)

    def _on_recommended_welcome(self, *_args) -> None:
        self._apply_defaults()
        if APP_EXE.exists():
            self._update_exe_hint()
            self._show("step2")
            return
        if self.exe_entry.get_text().strip() and Path(self.exe_entry.get_text().strip()).is_file():
            self._start_install()
        else:
            self._update_exe_hint()
            self._show("step2")
            self.exe_entry.grab_focus()

    def _on_recommended_step1(self, *_args) -> None:
        self.tablet_check.set_active(otd_present())

    def _on_recommended_step2(self, *_args) -> None:
        self._apply_defaults()
        if not self.exe_entry.get_text().strip():
            exe = detect_exe()
            if exe:
                self.exe_entry.set_text(exe)
        self.radio_vulkan.set_active(True)

    def _on_pick(self, _button: Gtk.Button) -> None:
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

    # ---------- instalación ----------
    def _start_install(self) -> None:
        if self.installing:
            return
        installed = APP_EXE.exists()
        exe = self.exe_entry.get_text().strip().strip('"').strip("'")
        if exe:
            exe = os.path.expanduser(exe)
        if not installed:
            if not exe:
                self.exe_hint.set_text("Elige el instalador .exe.")
                self.exe_entry.grab_focus()
                return
            if not Path(exe).is_file():
                self.exe_hint.set_text("No existe ese archivo.")
                self.exe_entry.grab_focus()
                return
        renderer = "vulkan" if self.radio_vulkan.get_active() else "opengl"
        args = ["bash", str(INSTALL_SH), "--renderer", renderer]
        if exe and not installed:
            args += ["--exe", exe]
        args += ["--tablet" if self.tablet_check.get_active() else "--no-tablet"]

        self.cancelled = False
        self.installing = True
        self.step3_title.set_text("Instalando…")
        self._set_progress(0.02, "Preparando instalación…")
        self.log_buffer.set_text("")
        self.details_expander.set_expanded(False)
        self.cancel_btn.set_visible(True)
        self.cancel_btn.set_sensitive(True)
        self.close_btn2.set_visible(False)
        self.open_btn.set_visible(False)
        self.retry_btn.set_visible(False)
        self._show("step3")
        threading.Thread(target=self._worker, args=(args,), daemon=True).start()

    def _worker(self, args: list[str]) -> None:
        try:
            self.proc = subprocess.Popen(
                args, cwd=str(REPO_DIR), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, bufsize=1, start_new_session=True,
                env={**os.environ, "KROMO_INSTALLER_GUI": "1"},
            )
        except Exception as exc:
            GLib.idle_add(self._done, 1, f"No se pudo ejecutar install.sh: {exc}")
            return
        assert self.proc.stdout is not None
        for raw in self.proc.stdout:
            clean = ANSI_RE.sub("", raw).replace("\r", "\n")
            for line in clean.splitlines():
                if line.strip():
                    GLib.idle_add(self._handle_line, line.rstrip())
        rc = self.proc.wait()
        GLib.idle_add(self._done, rc, "")

    def _handle_line(self, line: str) -> None:
        self._append_log(line)
        low = line.lower()
        if "descargando ge-proton" in low:
            self._set_progress(0.10, "Descargando runtime (GE-Proton)…")
        elif "verificando integridad" in low:
            self._set_progress(0.38, "Verificando runtime…")
        elif "extrayendo ge-proton" in low:
            self._set_progress(0.46, "Extrayendo runtime…")
        elif "creando prefijo" in low:
            self._set_progress(0.58, "Preparando entorno de Wine…")
        elif "instalando kromo studio dentro" in low:
            self._set_progress(0.70, "Instalando Kromo Studio…")
        elif "instalando puente de tableta" in low:
            self._set_progress(0.90, "Configurando tableta…")
        elif "instalación completada" in low:
            self._set_progress(1.0, "Terminando…")

    def _append_log(self, line: str) -> None:
        end = self.log_buffer.get_end_iter()
        text = self.log_buffer.get_text(self.log_buffer.get_start_iter(), end, True)
        prefix = "\n" if text and not text.endswith("\n") else ""
        self.log_buffer.insert(end, prefix + line)

    def _set_progress(self, fraction: float, message: str) -> None:
        self.progress.set_fraction(max(0.0, min(1.0, fraction)))
        self.progress_percent.set_text(f"{int(round(fraction * 100))} %")
        self.progress_status.set_text(message)

    def _cancel(self) -> None:
        if self.proc and self.installing:
            self.cancelled = True
            self.cancel_btn.set_sensitive(False)
            self.progress_status.set_text("Cancelando…")
            try:
                os.killpg(os.getpgid(self.proc.pid), signal.SIGTERM)
            except OSError:
                try:
                    self.proc.terminate()
                except OSError:
                    pass

    def _done(self, rc: int, note: str) -> None:
        self.installing = False
        self.proc = None
        self.cancel_btn.set_visible(False)
        self.cancel_btn.set_sensitive(True)
        if note:
            self._append_log(note)
        if self.cancelled:
            self.step3_title.set_text("Instalación cancelada")
            self.progress_status.set_text("")
            self.retry_btn.set_visible(True)
            self.close_btn2.set_visible(True)
            return
        if rc == 0:
            self._set_progress(1.0, "Kromo Studio está instalado.")
            self.step3_title.set_text("Listo")
            self.open_btn.set_visible(True)
            self.close_btn2.set_visible(True)
        else:
            self.step3_title.set_text("No se pudo instalar")
            self.progress_status.set_text("La instalación falló. Revisa los detalles.")
            self._append_log(f"ERROR: código de salida {rc}")
            self.details_expander.set_expanded(True)
            self.retry_btn.set_visible(True)
            self.close_btn2.set_visible(True)

    def _on_open(self, _button: Gtk.Button) -> None:
        launcher = Path.home() / ".local/bin/kromo-studio"
        if not launcher.exists():
            self.progress_status.set_text("No se encontró el lanzador ~/.local/bin/kromo-studio.")
            return
        try:
            subprocess.Popen([str(launcher)], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as exc:
            self.progress_status.set_text(f"No se pudo abrir Kromo Studio: {exc}")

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


def main() -> int:
    args = sys.argv[1:]
    screenshot_path = None
    preview_screen = None
    if "--screenshot" in args:
        i = args.index("--screenshot")
        if i + 1 < len(args):
            screenshot_path = args[i + 1]
    if "--screen" in args:
        i = args.index("--screen")
        if i + 1 < len(args):
            preview_screen = args[i + 1]
    app = InstallerApp(screenshot_path, preview_screen)
    return app.run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
