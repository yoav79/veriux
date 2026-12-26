@echo off
REM Instalación del servicio local de búsqueda de fotografías.
REM Crea un entorno virtual aislado en .venv e instala las dependencias.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if %ERRORLEVEL%==0 (
    py -3 -m venv .venv
  ) else (
    python -m venv .venv
  )
)

echo Instalando dependencias...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt

echo.
echo Instalación terminada.
echo Para iniciar el servicio: iniciar.bat
endlocal
