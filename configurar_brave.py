"""Guardar la clave de Brave fuera del proyecto."""
import getpass
import os
import tempfile
import warnings
from pathlib import Path
from servidor.biblioteca import directorio_datos


def guardar(clave):
    if not clave.isascii() or not clave.isprintable() or not clave or ' ' in clave:
        raise SystemExit("Clave vacía o inválida. No se hicieron cambios.")
    carpeta = directorio_datos().resolve()
    if Path(__file__).resolve().parent in (carpeta, *carpeta.parents):
        raise SystemExit("Usa un directorio de datos fuera del proyecto.")
    carpeta.mkdir(mode=0o700, parents=True, exist_ok=True)
    destino = carpeta / "brave.key"
    with tempfile.NamedTemporaryFile(dir=carpeta, delete=False) as f:
        f.write(clave.encode('ascii'))
    os.replace(f.name, destino)
    print("Clave guardada en", destino, "· Reinicia Veriux para probarla.")


if __name__ == '__main__':
    warnings.simplefilter("error", getpass.GetPassWarning)
    guardar(getpass.getpass("Pega la API key de Brave y pulsa Enter (oculta): ").strip())
