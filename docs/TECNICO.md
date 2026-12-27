# Documentación técnica

Esta guía es para quien quiere entender o ajustar la instalación. Si solo quieres instalar Kromo Studio, empieza por el [README](../README.md).

## Aviso

Proyecto comunitario no oficial, sin relación con el desarrollador de Kromo Studio. No incluye ni desbloquea funciones Pro. Kromo Studio y su logo pertenecen a su autor. Este repositorio solo aporta los scripts de instalación, el puente de tableta y una variante del logo con Tux para Linux.

## Requisitos

- Linux **x86_64** con sesión gráfica (Wayland recomendado; X11 también sirve).
- `bash`, `curl`, `tar`, `python3`, `sha512sum`, `grep` y `find`.
- Espacio libre: unos **3 GB** (GE-Proton + prefijo + Kromo Studio).
- El instalador oficial de Kromo Studio para Windows (`KromoStudio-Setup-1.1.24.exe` o superior), descargado de [kromostudioapp.com](https://kromostudioapp.com/).
- Opcional para presión de lápiz: [OpenTabletDriver](https://opentabletdriver.net/) con la tableta en **Artist Mode**.

## Qué hace el instalador

- Crea un prefijo de **Wine GE-Proton 11-20** aislado dentro de `$HOME`, sin tocar el Wine del sistema.
- Descarga GE-Proton 11-20 en `~/.local/share/kromo-studio-linux/cache` con verificación de integridad.
- Instala Kromo Studio en silencio dentro del prefijo, a partir del `.exe` oficial que aporta el usuario.
- Configura el renderizador elegido:
  - **Vulkan** (`--renderer vulkan`, por defecto): recomendado para PC moderna. Usa el driver Wayland de Wine con decoración de servidor y aceleración por GPU.
  - **OpenGL** (`--renderer opengl`): para gráfica integrada sencilla o equipos antiguos. Usa el driver X11/XWayland con Mesa OpenGL.
- Instala el puente `OpenTabletDriver → wintab32.dll` para que Kromo reciba presión, inclinación y botones del lápiz.
- Genera `~/.local/bin/kromo-studio`, una entrada de menú con el icono del proyecto y `~/.config/kromo-studio-linux/config`.

## Interfaz gráfica

La interfaz es un asistente GTK4 de cuatro pantallas (bienvenida, componentes, configuración y progreso).

- Se abre con `./install-gui.sh`, o con `./install.sh` sin argumentos si hay sesión gráfica.
- Sin clonar el repositorio:

  ```bash
  curl -fsSL https://raw.githubusercontent.com/Evergaster/kromo-studio-linux/main/install-gui.sh | bash
  ```

  El script descarga el repositorio en una carpeta temporal, abre la interfaz y la borra al cerrar.
- Usa GTK4 con PyGObject. Si no está disponible, `install-gui.sh` intenta usar `zenity`.
- Si no hay GTK4, PyGObject ni zenity, cae al instalador de terminal.

Para forzar el instalador de terminal:

```bash
./install.sh --cli
```

Para probar o capturar una pantalla de la interfaz:

```bash
python3 gui/installer.py --screenshot preview/gui-step2.png --screen step2
```

Pantallas disponibles para `--screen`: `welcome`, `step1`, `step2`, `step3`.

## Instalador de terminal

```bash
git clone https://github.com/Evergaster/kromo-studio-linux.git
cd kromo-studio-linux
./install.sh ~/Descargas/KromoStudio-Setup-1.1.24.exe
```

También funciona sin clonar:

```bash
curl -fsSL https://raw.githubusercontent.com/Evergaster/kromo-studio-linux/main/install.sh | bash -s -- ~/Descargas/KromoStudio-Setup-1.1.24.exe
```

El instalador pregunta:

```text
Elige el renderizador:
  1) Vulkan   (recomendado para PC moderna)
  2) OpenGL   (gráfica integrada sencilla / equipos antiguos)
```

### Opciones

```text
./install.sh [OPCIONES] [RUTA_AL_INSTALADOR.exe]

  --exe RUTA             Ruta al instalador oficial .exe
  --renderer vulkan|opengl
  --tablet               Activar el puente Wintab aunque OTD no esté corriendo ahora
  --no-tablet            No activar Wintab (usar entrada automática de Kromo)
  --reinstall            Reinstalar Kromo Studio aunque ya exista
  --cli                  Usar el instalador de terminal (no abrir la interfaz gráfica)
  -y, --yes              No preguntar confirmaciones
  -h, --help             Mostrar la ayuda
```

También puedes pasar `--renderer vulkan`, `--renderer opengl` y `--exe`.

## Rutas y configuración

| Qué | Dónde |
|---|---|
| Base de la instalación | `~/.local/share/kromo-studio-linux` |
| Prefijo de Wine | `~/.local/share/kromo-studio-linux/prefix` |
| Configuración del installer | `~/.config/kromo-studio-linux/config` |
| Lanzador | `~/.local/bin/kromo-studio` |
| Entrada de menú | `~/.local/share/applications/kromo-studio.desktop` |
| Puente instalado | `~/.local/share/kromo-studio-linux/bridge/kromo_tablet_bridge.py` |
| Log de Kromo Studio | `~/.local/share/kromo-studio-linux/prefix/drive_c/users/*/AppData/Local/KromoStudio/Kromo Studio/startup.log` |
| Log del puente | `$XDG_RUNTIME_DIR/kromo-tablet-bridge.log` |

### Cambiar de renderizador después

Vuelve a ejecutar el instalador desde el repo (no reinstala Kromo):

```bash
./install.sh --renderer opengl
./install.sh --renderer vulkan
```

La configuración queda en `~/.config/kromo-studio-linux/config` (`BASE`, `RENDERER`, `GRAPHICS`).

### Uso diario y variables

- Lanzar: `kromo-studio` o desde el menú de aplicaciones.
- Forzar renderizador en una ejecución concreta: `KROMO_RENDERER=opengl kromo-studio`.
- El lanzador arranca el puente de tableta automáticamente si detecta el dispositivo virtual de OTD.

## Renderizadores

| Renderizador | Para quién | Cómo se ejecuta |
|---|---|---|
| **Vulkan** | Recomendado para PC moderna | Driver Wayland de GE-Proton. En Umbriel recibe decoración del servidor y evita el bug de portapapeles de XWayland. Probado en iGPU Intel (ADL) y disponible en GPU AMD/NVIDIA con drivers Vulkan instalados. |
| **OpenGL** | Gráfica integrada sencilla / equipos antiguos | Driver X11 (XWayland) con Mesa OpenGL. En un equipo con Mesa funcionando usa la GPU integrada por hardware. |

Con GE-Proton, OpenGL con el driver Wayland cae a renderizado por software (`llvmpipe`); por eso el instalador usa X11 para OpenGL y Wayland para Vulkan.

Si estás en **Umbriel** y copias textos largos desde Kromo, prefiere **Vulkan**: Umbriel tiene un bug abierto con portapapeles XWayland ([#1118](https://github.com/noctalia-dev/umbriel/issues/1118)) que con OpenGL/X11 puede congelar el escritorio al usar «Copiar informe». El driver Wayland de Wine (`HKCU\Software\Wine\Drivers\Graphics = wayland`) evita ese camino.

## Tableta y presión

El repo incluye:

- `bridge/kromo_tablet_bridge.py`: lee el dispositivo virtual de OpenTabletDriver (`OpenTabletDriver Virtual Artist Tablet`) y escribe el estado en un archivo compartido.
- `assets/wintab32.dll` y `src/wintab32/`: DLL nativa que Kromo carga con `WINEDLLOVERRIDES=wintab32=n` y expone esos paquetes como WinTab.

Pasos si usas tableta:

1. Instala **OpenTabletDriver** y pon la salida en **Artist Mode** (crea el dispositivo virtual).
2. Si tu Huion/XP-Pen es capturada por `hid_uclogic` y OTD no la detecta:

   ```bash
   sudo modprobe -r hid_uclogic
   printf 'blacklist hid_uclogic\ninstall hid_uclogic /bin/false\n' | sudo tee /etc/modprobe.d/otd-uclogic.conf
   ```

   Después reinicia el demonio de OTD.
3. Ejecuta `./install.sh --tablet --renderer vulkan` o elige **Wintab** en *Preferencias → Lápiz y tableta* dentro de Kromo Studio.

El puente funciona con cualquier tableta que OpenTabletDriver exponga como dispositivo virtual (`OpenTabletDriver Virtual Artist Tablet`), leyendo su dispositivo evdev.

## Estructura del repositorio

```text
.
├── README.md                     # Guía para usuario final
├── docs/TECNICO.md               # Esta guía
├── install.sh                    # Instalador de terminal
├── install-gui.sh                # Lanzador del asistente gráfico
├── gui/installer.py              # Asistente GTK4
├── gui/install-zenity.sh         # Respaldo con zenity
├── uninstall.sh                  # Desinstalador
├── scripts/kromo-studio          # Lanzador instalado en ~/.local/bin
├── bridge/kromo_tablet_bridge.py # Puente evdev de OpenTabletDriver
├── src/wintab32/                 # Código fuente de wintab32.dll
├── assets/                       # Icono, logos con Tux y wintab32.dll
├── preview/                      # Capturas y vista previa
└── LICENSE
```

## Diagnóstico rápido

- **La ventana gráfica no abre:** instala GTK4 con PyGObject o `zenity`, o ejecuta `./install.sh --cli`. En Fedora suele estar con el escritorio; en otras distribuciones puede faltar el paquete de Python para GTK.
- **La tableta no da presión:** confirma que OTD está en Artist Mode y que existe el dispositivo virtual; revisa `$XDG_RUNTIME_DIR/kromo-tablet-bridge.log`.
- **Quiero reinstalar Kromo:** `./install.sh --reinstall --exe /ruta/KromoStudio-Setup-1.1.24.exe`.
- **Quiero cambiar de renderizador:** `./install.sh --renderer vulkan` u `./install.sh --renderer opengl`.
- **Kromo no abre:** revisa `startup.log` y las rutas de la tabla anterior.

## Créditos y licencia

- **Kromo Studio**: aplicación y marca de su autor. Descarga oficial en [kromostudioapp.com](https://kromostudioapp.com/).
- **Wine GE-Proton**: builds de [GloriousEggroll](https://github.com/GloriousEggroll/proton-ge-custom).
- **Tux**: mascota de Linux creada por Larry Ewing (`lewing@isc.tamu.edu`) con The GIMP; variante vectorial usada en el logo con fines de identificación del port a Linux.
- **Código de este repositorio** (scripts, puente y logo derivado para Linux): licencia [MIT](../LICENSE).
