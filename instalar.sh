#!/usr/bin/env bash
# Instalación del servicio local de búsqueda de fotografías.
# Crea un entorno virtual aislado en .venv e instala las dependencias.
set -euo pipefail
cd "$(dirname "$0")"

PY=""
for candidato in python3 python; do
  if command -v "$candidato" >/dev/null 2>&1; then PY="$candidato"; break; fi
done
if [ -z "$PY" ]; then
  echo "No se encontró Python 3. Instálalo y vuelve a ejecutar este script." >&2
  exit 1
fi

if [ ! -d .venv ]; then
  echo "Creando el entorno virtual aislado (.venv)..."
  "$PY" -m venv .venv
fi

echo "Instalando dependencias..."
./.venv/bin/python -m pip install --upgrade pip >/dev/null
./.venv/bin/python -m pip install -r requirements.txt

echo ""
echo "Instalación terminada."
echo "Para iniciar el servicio:  ./iniciar.sh   (Windows: iniciar.bat)"
