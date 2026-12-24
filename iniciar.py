"""Abre auto-minuta en Windows o Linux: base de datos, backend y frontend. Ctrl+C cierra todo.

Windows:  py iniciar.py
Linux:    python3 iniciar.py
"""

import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
WINDOWS = sys.platform == "win32"
VENV_PYTHON = BACKEND / ".venv" / ("Scripts/python.exe" if WINDOWS else "bin/python")
APP_URL = "http://127.0.0.1:5173"
API_URL = "http://127.0.0.1:8000/api/v1/config"


def is_in_use(port: int) -> bool:
    with socket.socket() as probe:
        return probe.connect_ex(("127.0.0.1", port)) == 0


def responds(url: str) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=2):
            return True
    except OSError:
        return False


def stop(processes: list[subprocess.Popen]) -> None:
    for process in processes:
        if process.poll() is None:
            process.terminate()
    for process in processes:
        try:
            process.wait(timeout=30)  # si se estaba grabando, transcribe lo pendiente
        except subprocess.TimeoutExpired:
            process.kill()


def main() -> None:
    node, docker = shutil.which("node"), shutil.which("docker")
    vite = FRONTEND / "node_modules" / "vite" / "bin" / "vite.js"
    if not (node and docker and VENV_PYTHON.exists() and vite.exists()):
        sys.exit("Falta instalar la app. Ejecuta primero instalar.py")

    for port in (8000, 5173):
        if is_in_use(port):
            sys.exit(f"El puerto {port} está ocupado. ¿Ya está abierta la app en otra terminal?")

    print("Encendiendo la base de datos...", flush=True)
    if subprocess.run([docker, "compose", "up", "-d", "--wait"], cwd=ROOT).returncode != 0:
        sys.exit("No se pudo encender la base de datos. ¿Está abierto Docker?")
    subprocess.run([VENV_PYTHON, "-m", "alembic", "upgrade", "head"], cwd=BACKEND, check=True)

    server = ["-m", "uvicorn", "src.main:app", "--host", "127.0.0.1", "--port", "8000"]
    processes: list[subprocess.Popen] = []
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        processes.append(subprocess.Popen([VENV_PYTHON, *server], cwd=BACKEND))
        processes.append(subprocess.Popen([node, vite], cwd=FRONTEND))
        opened = False
        while all(process.poll() is None for process in processes):
            if not opened and responds(API_URL):
                opened = True
                print(f"\nauto-minuta está lista en {APP_URL}  (Ctrl+C para cerrar)\n", flush=True)
                if "--sin-navegador" not in sys.argv:
                    webbrowser.open(APP_URL)
            time.sleep(1)
        sys.exit("Uno de los servicios se cerró: revisa el mensaje de más arriba.")
    except KeyboardInterrupt:
        pass
    finally:
        stop(processes)


if __name__ == "__main__":
    main()
