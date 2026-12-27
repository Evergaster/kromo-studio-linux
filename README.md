<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/logo-light.svg">
    <img src="assets/logo-light.svg" width="640" alt="Kromo Studio para Linux">
  </picture>
</p>

<p align="center">
  <img alt="Linux" src="https://img.shields.io/badge/Linux-x86__64-2b2f36?style=flat-square&logo=linux&logoColor=white">
  <img alt="Wine" src="https://img.shields.io/badge/Wine-GE--Proton%2011--20-5a5f6a?style=flat-square">
  <img alt="Renderer" src="https://img.shields.io/badge/render-Vulkan%20%7C%20OpenGL-7c8594?style=flat-square">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-5a5f6a?style=flat-square">
</p>

<p align="center">Instalador comunitario para usar <strong>Kromo Studio</strong> (la app de dibujo, ilustración y animación 2D de Windows) en Linux, con soporte de presión para tabletas vía <strong>OpenTabletDriver</strong>.</p>

---

## Qué hace este repositorio

- Instala **Kromo Studio** a partir del `.exe` oficial que tú descargues (no se redistribuye el programa).
- Usa **Wine GE-Proton 11-20** en un prefijo aislado dentro de tu `$HOME`, sin tocar el Wine del sistema.
- Permite elegir el renderizador:
  - **Vulkan** — **(recomendado para PC moderna)**. Funciona sobre el driver Wayland de Wine con decoración del servidor (sin barra azul de Windows) y aceleración por GPU.
  - **OpenGL** — pensado para **gráfica integrada sencilla** o equipos antiguos. Usa X11/XWayland para aprovechar Mesa OpenGL.
- Incluye un puente **OpenTabletDriver → `wintab32.dll`** para que Kromo reciba presión, inclinación y botones del lápiz.
- Crea el lanzador `kromo-studio` y una entrada de menú con el icono del proyecto.

> **Aviso:** proyecto no oficial, sin relación con el desarrollador de Kromo Studio. No incluye ni desbloquea funciones Pro: usa el instalador oficial que tú aportas. Kromo Studio y su logo pertenecen a su autor; este repo solo aporta los scripts de instalación, el puente de tableta y una variante del logo con Tux para Linux.

## Requisitos

- Linux **x86_64** con sesión gráfica (Wayland recomendado; X11 también sirve).
- `bash`, `curl`, `tar`, `python3` y `sha512sum`.
- Espacio libre: unos **3 GB** (GE-Proton + prefijo + Kromo Studio).
- El instalador oficial de Kromo Studio para Windows (**`KromoStudio-Setup-1.1.24.exe`** o superior). Descárgalo desde [kromostudioapp.com](https://kromostudioapp.com/) y guárdalo donde quieras.
- Opcional para presión de lápiz: [OpenTabletDriver](https://opentabletdriver.net/) con la tableta en **Artist Mode**.

## Instalación

### Interfaz gráfica (recomendado para usuario común)

<p align="center">
  <img src="preview/gui-wizard.png" width="740" alt="Asistente gráfico de Kromo Studio para Linux">
</p>

```bash
git clone https://github.com/Evergaster/kromo-studio-linux.git
cd kromo-studio-linux
./install-gui.sh
```

También `./install.sh` sin argumentos abre el asistente si estás en una sesión gráfica. Son cuatro pantallas: bienvenida, qué instalar (Kromo Studio, puente de tableta y lanzador), configuración (archivo `.exe`, renderizador Vulkan u OpenGL y carpeta) y progreso.

El usuario solo:

1. Descarga el `.exe` oficial de Kromo Studio y pulsa **Elegir .exe…** (o **Instalación recomendada** si detecta el archivo).
2. Elige **Vulkan — recomendado para PC moderna** u **OpenGL — gráfica integrada sencilla / equipos antiguos**.
3. Pulsa **Instalar** y espera; al terminar puede abrir Kromo Studio desde la misma ventana.

La interfaz es un asistente GTK4 con estilo oscuro de Kromo, sin línea de versión ni tamaño, con botones al **Repositorio** y a **Kromo Studio oficial** en la esquina inferior izquierda. Usa GTK4 con PyGObject (presente en Fedora/Ubuntu de escritorio) y tiene respaldo automático con **zenity**; si no hay ninguno, cae al instalador de terminal.

### Instalador de terminal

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

También puedes pasarlo directo con `--renderer vulkan` u `--renderer opengl`, y la ruta del `.exe` con `--exe`.

Al terminar:

```bash
kromo-studio
```

### Cambiar de renderizador después

Vuelve a ejecutar el instalador desde el repo (no reinstala Kromo):

```bash
./install.sh --renderer opengl   # o: --renderer vulkan
```

La configuración queda en `~/.config/kromo-studio-linux/config`.

## Renderizadores

| Renderizador | Para quién | Cómo se ejecuta |
|---|---|---|
| **Vulkan** | **(recomendado para PC moderna)** | Driver Wayland de GE-Proton. En Umbriel recibe decoración del servidor y evita el bug de portapapeles de XWayland. Probado en iGPU Intel (ADL) y disponible en GPU AMD/NVIDIA con drivers Vulkan instalados. |
| **OpenGL** | Gráfica integrada sencilla / equipos antiguos | Driver X11 (XWayland) con Mesa OpenGL. En un equipo con Mesa funcionando usa la GPU integrada por hardware. |

Si estás en **Umbriel** y copias textos largos desde Kromo, prefiere **Vulkan**: Umbriel tiene un bug abierto con portapapeles XWayland ([#1118](https://github.com/noctalia-dev/umbriel/issues/1118)) que con OpenGL/X11 puede congelar el escritorio al usar «Copiar informe».

## Tableta y presión

El repo incluye:

- `bridge/kromo_tablet_bridge.py`: lee el dispositivo virtual de OpenTabletDriver (`OpenTabletDriver Virtual Artist Tablet`) y escribe el estado en un archivo compartido.
- `assets/wintab32.dll` + `src/wintab32/`: DLL nativa que Kromo carga con `WINEDLLOVERRIDES=wintab32=n` y expone esos paquetes como WinTab.

Pasos si usas tableta:

1. Instala **OpenTabletDriver** y pon la salida en **Artist Mode** (crea el dispositivo virtual).
2. Si tu Huion/XP-Pen es capturada por `hid_uclogic` y OTD no la detecta:
   ```bash
   sudo modprobe -r hid_uclogic
   printf 'blacklist hid_uclogic\ninstall hid_uclogic /bin/false\n' | sudo tee /etc/modprobe.d/otd-uclogic.conf
   ```
   y reinicia el demonio de OTD.
3. Ejecuta `./install.sh --tablet --renderer vulkan` (o elige **Wintab** en *Preferencias → Lápiz y tableta* dentro de Kromo).

El lanzador arranca el puente automáticamente si detecta el dispositivo virtual de OTD.

## Uso diario

- Lanzar: `kromo-studio` o desde el menú de aplicaciones (**Kromo Studio**).
- Forzar renderizador en una ejecución concreta: `KROMO_RENDERER=opengl kromo-studio`.
- Logs: `~/.local/share/kromo-studio-linux/prefix/drive_c/users/*/AppData/Local/KromoStudio/Kromo Studio/startup.log` y `$XDG_RUNTIME_DIR/kromo-tablet-bridge.log`.

## Desinstalar

```bash
./uninstall.sh
```

Borra el prefijo, el lanzador, el icono y la configuración del repo. Tus proyectos de Kromo que estén fuera de esas rutas no se tocan.

## Estructura

```text
.
├── install.sh                    # Instalador (descarga GE-Proton, prefijo, .exe, renderer y tableta)
├── uninstall.sh                  # Desinstalador
├── scripts/kromo-studio          # Lanzador instalado en ~/.local/bin
├── bridge/kromo_tablet_bridge.py # Puente evdev de OpenTabletDriver
├── src/wintab32/                 # Código fuente de wintab32.dll
├── assets/                       # Icono, logos con Tux y wintab32.dll
└── preview/                      # Vista previa del repositorio
```

## Créditos y licencia

- **Kromo Studio**: aplicación y marca de su autor. Descarga oficial en [kromostudioapp.com](https://kromostudioapp.com/).
- **Wine GE-Proton**: builds de [GloriousEggroll](https://github.com/GloriousEggroll/proton-ge-custom).
- **Tux**: mascota de Linux creada por Larry Ewing (`lewing@isc.tamu.edu`) con The GIMP; variante vectorial usada en el logo con fines de identificación del port a Linux.
- **Código de este repositorio** (scripts, puente y logo derivado para Linux): licencia [MIT](LICENSE).
