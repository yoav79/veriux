@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Guarda actualizar.bat junto a iniciar.bat en la carpeta instalada de Veriux.
  pause
  exit /b 1
)
(
  ".venv\Scripts\python.exe" -c "import sys,pathlib; p=pathlib.Path(sys.argv[1]); exec(compile(p.read_text(encoding='utf-8-sig').split('\n# PYTHON\n',1)[1],str(p),'exec'))" "%~f0"
  if errorlevel 1 (
    pause
    exit /b 1
  )
  pause
  exit /b 0
)
# PYTHON
import filecmp
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path.cwd()
BRANCH = "feature/seleccion-simple-vero"
REPO = "https://github.com/yoav79/veriux"
ZIP_URL = REPO + "/archive/refs/heads/" + BRANCH + ".zip"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def dependencies(requirements):
    subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                    "--only-binary=:all:", "-r", str(requirements)], check=True)


def update_git(tmp):
    if git("branch", "--show-current") != BRANCH:
        raise ValueError("La carpeta usa otra rama. Se conserva tal como esta.")
    git("fetch", REPO + ".git", "refs/heads/" + BRANCH)
    target = git("rev-parse", "FETCH_HEAD")
    git("merge-base", "--is-ancestor", "HEAD", target)
    if git("diff", "--name-only") or git("diff", "--cached", "--name-only"):
        raise ValueError("Hay cambios locales en archivos del programa. Revisa esos cambios antes de actualizar.")
    requirements = tmp / "requirements.txt"
    requirements.write_text(git("show", target + ":requirements.txt") + "\n", encoding="utf-8")
    dependencies(requirements)
    # Primera instalacion: el usuario pudo descargar este mismo BAT antes del pull.
    script = ROOT / "actualizar.bat"
    backup = tmp / "actualizar.bat"
    if not git("ls-files", "--", script.name):
        upstream = git("show", target + ":actualizar.bat")
        if script.read_text(encoding="utf-8-sig").strip() != upstream.strip():
            raise ValueError("La copia local de actualizar.bat difiere de GitHub. Conserva la copia y actualiza con Git.")
        shutil.copy2(script, backup)
        script.unlink()
    try:
        git("merge", "--ff-only", target)
    except Exception:
        if backup.exists() and not script.exists():
            shutil.copy2(backup, script)
        raise


def install_zip(archive, tmp):
    # Solo codigo y recursos del programa. No copiar datos, Excel, claves ni entornos.
    stage = tmp / "programa"
    stage.mkdir()
    with ZipFile(archive) as z:
        for item in z.infolist():
            parts = item.filename.split("/")
            if item.is_dir() or len(parts) < 2:
                continue
            if any(not part or part in {".", ".."} or "\\" in part or ":" in part for part in parts):
                raise ValueError("ZIP con ruta no valida.")
            if parts[0] != "veriux-feature-seleccion-simple-vero":
                raise ValueError("El ZIP no corresponde a la rama de Vero.")
            dest = stage.joinpath(*parts[1:])
            top = parts[1]
            if len(parts) == 2:
                allowed = dest.suffix.lower() in {".js", ".html", ".css", ".py", ".bat", ".md", ".sh"} or top in {"logo.webp", "requirements.txt"}
            else:
                allowed = top in {"servidor", "extension-chrome"} and dest.suffix.lower() in {".py", ".js", ".json", ".html", ".css", ".png", ".md"}
            if allowed:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(item) as src, dest.open("wb") as out:
                    shutil.copyfileobj(src, out)
    for name in ("ABRIR.html", "iniciar.bat", "servidor/app.py", "familias.js", "requirements.txt"):
        if not (stage / name).is_file():
            raise ValueError("ZIP incompleto: falta " + name)
    dependencies(stage / "requirements.txt")
    changed = []
    backup = None
    for src in sorted(stage.rglob("*")):
        if not src.is_file():
            continue
        dest = ROOT / src.relative_to(stage)
        if dest.exists() and filecmp.cmp(src, dest, shallow=False):
            continue
        changed.append((src, dest))
    if changed:
        backup = Path(tempfile.mkdtemp(prefix="Veriux-respaldo-programa-", dir=ROOT.parent))
        print("Respaldo del codigo anterior:", backup)
    written = []
    try:
        for src, dest in changed:
            saved = None
            if dest.exists():
                saved = backup / src.relative_to(stage)
                saved.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, saved)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as out:
                temp = Path(out.name)
            try:
                shutil.copy2(src, temp)
                os.replace(temp, dest)
            finally:
                temp.unlink(missing_ok=True)
            written.append((dest, saved))
    except Exception:
        for dest, saved in reversed(written):
            if saved:
                shutil.copy2(saved, dest)
            else:
                dest.unlink()
        raise


def main():
    port = int(os.getenv("VERIUX_PUERTO") or 8765)
    with socket.socket() as sock:
        if sock.connect_ex(("127.0.0.1", port)) == 0:
            raise ValueError("Guarda tu tanda y detiene Veriux con Ctrl+C en la ventana del servidor. Luego vuelve a abrir actualizar.bat.")
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        if (ROOT / ".git").exists():
            update_git(tmp)
        else:
            archive = tmp / "veriux.zip"
            print("Descargando la version de Vero desde GitHub...", flush=True)
            try:
                with urlopen(ZIP_URL, timeout=60) as src, archive.open("wb") as out:
                    shutil.copyfileobj(src, out)
            except OSError:
                print("Descarga el ZIP desde tu navegador:", ZIP_URL)
                archive = Path(input("Pega aqui la ruta del ZIP descargado: ").strip().strip('"'))
            install_zip(archive, tmp)
    print("Actualizacion terminada. Abre iniciar.bat para usar Veriux.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("No se completo la actualizacion:", error, file=sys.stderr)
        sys.exit(1)
