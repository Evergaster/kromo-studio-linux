<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/logo-light.svg">
    <img src="assets/logo-light.svg" width="640" alt="Kromo Studio para Linux">
  </picture>
</p>

<p align="center">
  <img alt="Linux" src="https://img.shields.io/badge/Linux-x86__64-2b2f36?style=flat-square&logo=linux&logoColor=white">
  <img alt="Licencia" src="https://img.shields.io/badge/licencia-MIT-5a5f6a?style=flat-square">
</p>

<p align="center">Instalador con interfaz gráfica para usar <strong>Kromo Studio</strong> en Linux.</p>

---

## Qué es

Este instalador prepara Kromo Studio en tu equipo a partir del archivo `.exe` oficial que descargas de [kromostudioapp.com](https://kromostudioapp.com/). Tú eliges dónde está el `.exe`, qué motor gráfico usar y, si tienes tableta, si quieres activar la presión del lápiz. El resto lo hace el asistente.

No es un proyecto oficial de Kromo Studio ni incluye funciones Pro: Kromo Studio se descarga aparte y sigue siendo tuyo.

## Antes de empezar

- Linux **x86_64** con escritorio (Wayland o X11).
- Alrededor de **3 GB** libres.
- El instalador oficial de Kromo Studio para Windows (`.exe`), descargado de [kromostudioapp.com](https://kromostudioapp.com/).
- Opcional: si usas tableta, ten [OpenTabletDriver](https://opentabletdriver.net/) instalado y la tableta en **Artist Mode**.

## Cómo instalar

<p align="center">
  <img src="preview/gui-wizard.png" width="740" alt="Asistente de instalación de Kromo Studio para Linux">
</p>

Clona el repositorio y abre el asistente:

```bash
git clone https://github.com/Evergaster/kromo-studio-linux.git
cd kromo-studio-linux
./install-gui.sh
```

¿Prefieres descargar el ZIP? Pulsa **Code → Download ZIP**, descomprímelo, abre una terminal en esa carpeta y ejecuta `bash install-gui.sh`.

En la ventana:

1. Elige el archivo **KromoStudio-Setup-….exe** que descargaste.
2. Elige **Vulkan** si tienes una PC moderna, u **OpenGL** si tu equipo tiene una gráfica integrada sencilla o es más antiguo.
3. Pulsa **Instalar** y espera a que termine. Al final puedes abrir Kromo Studio desde el mismo asistente.

El instalador no modifica tu configuración del escritorio ni el Wine del sistema. Todo queda dentro de tu carpeta de usuario.

## Cómo abrir Kromo Studio

- Busca **Kromo Studio** en el menú de aplicaciones.
- O escribe `kromo-studio` en una terminal.

## Desinstalar

Desde la carpeta del repositorio:

```bash
./uninstall.sh
```

Se borran el lanzador, el acceso en el menú y los archivos que instaló este asistente. Tus proyectos de Kromo Studio no se tocan.

## Si algo no funciona

En [docs/TECNICO.md](docs/TECNICO.md) están las soluciones para los casos habituales: la ventana no abre, la tableta no tiene presión, cambiar de renderizador, instalar desde la terminal y ver los registros.

## Créditos y licencia

- **Kromo Studio** es una aplicación de su autor; su nombre y su logo le pertenecen. Descarga oficial: [kromostudioapp.com](https://kromostudioapp.com/).
- El código de este repositorio (scripts, puente de tableta e icono derivado con Tux) usa licencia [MIT](LICENSE).
- Créditos completos y detalles técnicos en [docs/TECNICO.md](docs/TECNICO.md).
