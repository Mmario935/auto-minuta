"""GPU NVIDIA: qué hay en el equipo y cómo encuentra CTranslate2 las librerías de CUDA 12.

PyTorch trae su propia versión de CUDA, así que las de CTranslate2 (faster-whisper) se instalan
aparte, en `<entorno virtual>/cuda12` (lo hace instalar.py), para que no se pisen.
"""

import ctypes
import logging
import os
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger(__name__)

CUDA_DIR = Path(sys.prefix) / "cuda12" / "nvidia"
# En orden: cada una necesita que la anterior ya esté cargada.
_LINUX_LIBRARIES = (
    "cublas/lib/libcublasLt.so.12",
    "cublas/lib/libcublas.so.12",
    "cudnn/lib/libcudnn.so.9",
)


@dataclass(frozen=True, slots=True)
class Gpu:
    name: str
    memory_mb: int


@lru_cache(maxsize=1)
def prepare_cuda_libraries() -> None:
    """Deja las librerías de CUDA 12 a la vista del proceso. Si no están instaladas no hace nada:
    puede que el sistema ya las tenga."""
    if not CUDA_DIR.is_dir():
        return
    if sys.platform == "win32":
        folders = [str(path) for path in (CUDA_DIR / "cublas/bin", CUDA_DIR / "cudnn/bin")]
        for folder in folders:
            os.add_dll_directory(folder)
        # cuDNN carga sus módulos buscando en PATH.
        os.environ["PATH"] = os.pathsep.join([*folders, os.environ.get("PATH", "")])
        return
    for library in _LINUX_LIBRARIES:
        try:
            ctypes.CDLL(str(CUDA_DIR / library), mode=ctypes.RTLD_GLOBAL)
        except OSError as exc:
            logger.warning("No se pudo cargar %s: %s", library, exc)


@lru_cache(maxsize=1)
def detect_gpu() -> Gpu | None:
    """La primera GPU NVIDIA del equipo, según nvidia-smi (viene con el driver)."""
    try:
        output = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout
        name, memory = output.splitlines()[0].rsplit(",", 1)
        return Gpu(name.strip(), int(memory))
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None
