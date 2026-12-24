"""Prepara auto-minuta en Windows o Linux. Se puede repetir: no borra datos ni configuración.

Windows:  py instalar.py
Linux:    python3 instalar.py

Necesita Python 3.12 o 3.13 (o uv, que lo descarga), Node.js 20+ y Docker.
"""

import secrets
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = BACKEND / ".venv"
WINDOWS = sys.platform == "win32"
VENV_PYTHON = VENV / ("Scripts/python.exe" if WINDOWS else "bin/python")

TORCH = "torch==2.16.0"
TORCH_CPU_INDEX = "https://download.pytorch.org/whl/cpu"
TORCH_WINDOWS_GPU_INDEX = "https://download.pytorch.org/whl/cu132"  # en PyPI, solo trae CPU
CUDA12 = ["nvidia-cublas-cu12>=12.9,<13", "nvidia-cudnn-cu12>=9,<10"]


def step(message: str) -> None:
    print(f"\n==> {message}", flush=True)


def run(*command: object, cwd: Path = ROOT) -> None:
    subprocess.run([str(part) for part in command], cwd=cwd, check=True)


def find_tool(name: str, hint: str) -> str:
    # En Windows npm es "npm.cmd": shutil.which encuentra la ruta completa.
    path = shutil.which(name)
    if path is None:
        sys.exit(f"Falta {name}. {hint}")
    return path


def is_supported(python: list[str]) -> bool:
    check = "import sys; sys.exit(not (3, 12) <= sys.version_info[:2] <= (3, 13))"
    try:
        return subprocess.run([*python, "-c", check], capture_output=True).returncode == 0
    except OSError:
        return False


def create_venv() -> None:
    if is_supported([str(VENV_PYTHON)]):
        print("El entorno ya existe.")
        return
    if VENV.exists():
        sys.exit(f"{VENV} no sirve (¿otra versión de Python?). Bórralo y vuelve a ejecutar esto.")
    candidates = [[sys.executable], ["python3.13"], ["python3.12"]]
    if WINDOWS:
        candidates += [["py", "-3.13"], ["py", "-3.12"]]
    for python in candidates:
        if is_supported(python):
            run(*python, "-m", "venv", VENV)
            return
    if uv := shutil.which("uv"):
        run(uv, "venv", "--python", "3.13", VENV)
        return
    sys.exit("Falta Python 3.12 o 3.13. Instálalo, o instala uv: https://docs.astral.sh/uv/")


def pip_install(*args: object) -> None:
    if uv := shutil.which("uv"):
        run(uv, "pip", "install", "--python", VENV_PYTHON, *args, cwd=BACKEND)
    else:
        run(VENV_PYTHON, "-m", "pip", "install", *args, cwd=BACKEND)


def install_backend(gpu: bool) -> None:
    if not gpu:
        pip_install(TORCH, "--index-url", TORCH_CPU_INDEX)
    elif WINDOWS:
        pip_install(TORCH, "--index-url", TORCH_WINDOWS_GPU_INDEX)
    pip_install("-r", BACKEND / "requirements" / "dev.txt")

    # faster-whisper usa CUDA 12 y PyTorch trae otra versión: van en carpetas separadas.
    target = VENV / "cuda12"
    if gpu and not (target / "nvidia" / "cudnn").is_dir():
        step("Instalando las librerías de CUDA 12 (unos 2 GB en disco)")
        pip_install("--target", target, "--no-deps", *CUDA12)


def create_env_file() -> None:
    """Crea backend/.env con su clave propia, o le agrega a uno existente solo lo que falta."""
    path = BACKEND / ".env"
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    present = {}
    for line in text.splitlines():
        name, separator, value = line.partition("=")
        if separator and not name.lstrip().startswith("#"):
            present[name.strip()] = value.split(" #")[0].strip()

    missing = {
        "DATABASE_URL": "postgresql+asyncpg://auto_minuta:auto_minuta@127.0.0.1:5432/auto_minuta",
        "AUTH_JWT_SECRET": secrets.token_urlsafe(48),
    }
    lines = [f"{name}={value}" for name, value in missing.items() if not present.get(name)]
    if not lines:
        print("backend/.env ya está completo.")
        return
    if text and not text.endswith("\n"):
        text += "\n"
    path.write_text(text + "\n".join(lines) + "\n", encoding="utf-8")
    print("Agregado a backend/.env:", ", ".join(line.split("=")[0] for line in lines))


def main() -> None:
    npm = find_tool("npm", "Instala Node.js 20 o superior: https://nodejs.org/")
    find_tool("docker", "Se usa para la base de datos: https://docs.docker.com/get-docker/")
    gpu = shutil.which("nvidia-smi") is not None

    step("Creando el entorno de Python")
    create_venv()
    step(f"Instalando el backend ({'con GPU NVIDIA' if gpu else 'sin GPU NVIDIA'})")
    install_backend(gpu)
    step("Configurando")
    create_env_file()
    step("Instalando el frontend")
    run(npm, "ci", cwd=FRONTEND)
    step("Descargando el modelo de Whisper para este equipo")
    run(VENV_PYTHON, "-m", "scripts.download_model", cwd=BACKEND)

    print(f"\nListo. Para abrir la app:  {'py' if WINDOWS else 'python3'} iniciar.py")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"\nFalló: {' '.join(exc.cmd)}")
