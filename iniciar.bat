@echo off
REM Inicia el servicio local de búsqueda y abre el navegador.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Falta el entorno virtual. Ejecuta primero instalar.bat
  exit /b 1
)

if "%VERIUX_PUERTO%"=="" set VERIUX_PUERTO=8765

if not "%VERIUX_NO_ABRIR%"=="1" (
  start "" "http://127.0.0.1:%VERIUX_PUERTO%/"
)

echo Reyes Studio en http://127.0.0.1:%VERIUX_PUERTO%/   (Ctrl+C para detener)
".venv\Scripts\python.exe" -m uvicorn servidor.app:app --host 127.0.0.1 --port %VERIUX_PUERTO%
endlocal
