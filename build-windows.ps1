$ErrorActionPreference = "Stop"

# Coloca ffmpeg.exe y ffprobe.exe en la carpeta ffmpeg antes de ejecutar.
foreach ($tool in @("ffmpeg.exe", "ffprobe.exe", "LICENSE.txt")) {
    if (-not (Test-Path (Join-Path "ffmpeg" $tool))) {
        throw "Falta ffmpeg/$tool. Consulta README.md."
    }
}

New-Item -ItemType Directory -Force build | Out-Null
python -c "import tomllib; lock=tomllib.load(open('uv.lock','rb')); print(chr(10).join(p['name']+'=='+p['version'] for p in lock['package'] if p['name'] != 'pylicore'))" | Set-Content -Encoding ascii build/runtime-constraints.txt
if ($LASTEXITCODE -ne 0) { throw "No se pudieron leer las versiones de uv.lock." }
python -m pip install --constraint build/runtime-constraints.txt "pywebview==6.2.1" "pyinstaller==6.17.0" "pillow==12.0.0"
if ($LASTEXITCODE -ne 0) { throw "No se pudieron instalar las dependencias." }
python -c "from PIL import Image; Image.open('assets/pylicore-logo.png').convert('RGBA').save('pylicore.ico', sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])"
if ($LASTEXITCODE -ne 0) { throw "No se pudo generar el icono." }
python -m PyInstaller --noconfirm --onefile --windowed --name Pylicore --icon pylicore.ico --add-data "ffmpeg/LICENSE.txt;ffmpeg" --add-binary "ffmpeg/ffmpeg.exe;ffmpeg" --add-binary "ffmpeg/ffprobe.exe;ffmpeg" pylicore.py
if ($LASTEXITCODE -ne 0) { throw "No se pudo generar Pylicore.exe." }
Write-Host "Ejecutable generado: dist/Pylicore.exe"
