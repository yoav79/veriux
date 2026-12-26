#!/usr/bin/env bash
# Inicia el servicio local de búsqueda y abre el navegador.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -x .venv/bin/python ]; then
  echo "Falta el entorno virtual. Ejecuta primero:  ./instalar.sh" >&2
  exit 1
fi

PUERTO="${VERIUX_PUERTO:-8765}"
DIRECCION="http://127.0.0.1:${PUERTO}/"

if [ "${VERIUX_NO_ABRIR:-0}" != "1" ]; then
  (
    sleep 2
    if command -v xdg-open >/dev/null 2>&1; then xdg-open "$DIRECCION"
    elif command -v open >/dev/null 2>&1; then open "$DIRECCION"
    else ./.venv/bin/python -c "import webbrowser; webbrowser.open('$DIRECCION')" 2>/dev/null || true
    fi
  ) &
fi

echo "Reyes Studio en $DIRECCION  (Ctrl+C para detener)"
exec ./.venv/bin/python -m uvicorn servidor.app:app --host 127.0.0.1 --port "$PUERTO"
