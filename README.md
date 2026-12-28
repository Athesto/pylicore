# Pylicore 🦋

<img src="assets/pylicore-logo.png" alt="Logo de Pylicore" width="180">

Reproductor de video para estudiar, inspirado en la mariposa *Callicore*. Permite guardar marcas, navegar capítulos y ver subtítulos en una sola ventana.

## Identidad visual

El nombre y el logo se inspiran en las mariposas del género *Callicore*. Sus alas evocan una cinta de película y la paleta de azules, violetas y dorados toma como referencia la ilustración de Ryky guardada en `assets/`.

![Vista de Pylicore en macOS](assets/mac-view.png)

## Descargar para Windows

Descarga Pylicore.exe desde [Releases](https://github.com/Athesto/pylicore/releases) y ábrelo. Incluye Python y FFmpeg.

## Requisitos para ejecutar desde Python

- Python 3.11–3.13 y [uv](https://docs.astral.sh/uv/getting-started/installation/).
- FFmpeg y ffprobe en el PATH para preparar archivos MKV y leer capítulos y subtítulos integrados.
- En Windows, el entorno WebView2; en macOS, WebKit incluido en el sistema.

## Ejecutar

```sh
uv run pylicore.py
```

Opcionalmente, pasa la ruta de un video:

```sh
uv run pylicore.py /ruta/al/video.mkv
```

El único archivo necesario de Pylicore es `pylicore.py`: `uv` instala pywebview en un entorno aislado usando los metadatos incluidos en el script. FFmpeg se instala por separado. También puedes instalar pywebview manualmente y ejecutar `python pylicore.py`.

Los MKV se preparan con FFmpeg en una carpeta temporal. En Windows se convierten también los MP4 y otros formatos nativos cuando se detectan códecs incompatibles con WebView2: se copian los flujos compatibles y se convierten los demás, lo que puede tardar. Los formatos y códecs reproducibles dependen del sistema. Las marcas se guardan junto al video en un archivo `.cap.txt`.

Atajos: espacio para reproducir o pausar, flechas para avanzar o retroceder, `[` y `]` para velocidad, `1` para velocidad normal y `B` para agregar una marca.

## Generar un ejecutable para Windows

En Windows, coloca `ffmpeg.exe`, `ffprobe.exe` y su `LICENSE.txt` de una distribución compatible en la carpeta `ffmpeg/`. Con Python instalado, ejecuta en PowerShell:

```powershell
./build-windows.ps1
```

El resultado es `dist/Pylicore.exe`. PyInstaller incluye Python, pywebview y los ejecutables de FFmpeg en ese archivo; al iniciarlo extrae sus componentes en una carpeta temporal. WebView2 debe estar disponible en Windows. La distribución de FFmpeg tiene requisitos de licencia y de código fuente que dependen de la compilación elegida. El ejecutable sin firma puede provocar advertencias de Windows.

## Publicación en GitHub

La etiqueta `v0.1.0` (o la correspondiente a la versión de `pyproject.toml`) activa GitHub Actions, que verifica las pruebas de Python, los binarios incluidos, la conversión MKV y la reproducción en WebView2 antes de publicar el ejecutable portable de Windows y el script Python. El ejecutable incluye FFmpeg y ffprobe, compilados desde sus fuentes en CI. Los usuarios de Windows solo descargan Pylicore.exe; WebView2 viene incluido en Windows 11. La publicación adjunta también las fuentes exactas de FFmpeg y x264 y su licencia GPLv2 para consulta.

## Code Signing Policy

Planned code signing: Free code signing provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/), subject to acceptance into the open-source program.

Pylicore releases are built from the public source repository using the [GitHub Actions release workflow](.github/workflows/release.yml). The project maintainer will be responsible for approving releases submitted for signing. Signing has not yet been enabled; current binaries are unsigned.

See the [Privacy Statement](https://athesto.github.io/pylicore/privacy.html) for information about local data processing.

## Privacidad

Pylicore procesa los archivos en el equipo sin incorporar telemetría. Consulta la [declaración de privacidad](https://athesto.github.io/pylicore/privacy.html) para conocer el tratamiento de archivos, marcas y conexiones locales.

## Organización del proyecto

- `pylicore.py`: aplicación completa, con HTML, CSS y JavaScript integrados.
- `assets/`: logo, captura y referencias visuales.
- `prototypes/`: versión inicial de la interfaz y el motor, como referencia de desarrollo.
- `scripts/` y `tests/`: compilación de FFmpeg y pruebas de regresión.
