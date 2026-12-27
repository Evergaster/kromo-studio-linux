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

<p align="center">Instalador para usar <strong>Kromo Studio</strong> en Linux.</p>

---

## Qué es

Este instalador prepara Kromo Studio en tu equipo a partir del archivo `.exe` oficial que descargas de [kromostudioapp.com](https://kromostudioapp.com/). Tú indicas dónde está el `.exe`, eliges el motor gráfico y, si tienes tableta, puedes activar la presión del lápiz.

No es un proyecto oficial de Kromo Studio ni incluye funciones Pro: Kromo Studio se descarga aparte y sigue siendo tuyo.

## Antes de empezar

- Linux **x86_64** con escritorio (Wayland o X11).
- Alrededor de **3 GB** libres.
- El instalador oficial de Kromo Studio para Windows (`.exe`), descargado de [kromostudioapp.com](https://kromostudioapp.com/).
- Opcional: si usas tableta, ten [OpenTabletDriver](https://opentabletdriver.net/) instalado y la tableta en **Artist Mode**.

## Cómo instalar sin clonar el repositorio

Abre una terminal y ejecuta:

```bash
curl -fsSL https://raw.githubusercontent.com/Evergaster/kromo-studio-linux/main/install.sh | bash -s -- ~/Descargas/KromoStudio-Setup-1.1.24.exe
```

Cambia `~/Descargas/KromoStudio-Setup-1.1.24.exe` por la ruta real del `.exe` que descargaste.

El comando descarga lo necesario y hace la instalación. Cuando pregunte por el renderizador, elige:

- **Vulkan** (recomendado para PC moderna)
- **OpenGL** (gráfica integrada sencilla o equipos antiguos)

Al terminar, abre Kromo Studio desde el menú de aplicaciones o escribe `kromo-studio` en una terminal.

## Desinstalar

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/Evergaster/kromo-studio-linux/main/uninstall.sh)
```

Te pedirá confirmación antes de borrar. Tus proyectos de Kromo Studio no se tocan.

## Si algo no funciona

Las soluciones a los casos habituales están en [docs/TECNICO.md](docs/TECNICO.md). Ahí también está la documentación técnica para quien quiera ajustar la instalación.

## Créditos y licencia

- **Kromo Studio** es una aplicación de su autor; su nombre y su logo le pertenecen. Descarga oficial: [kromostudioapp.com](https://kromostudioapp.com/).
- El código de este repositorio usa licencia [MIT](LICENSE).
- Créditos completos y detalles técnicos en [docs/TECNICO.md](docs/TECNICO.md).
