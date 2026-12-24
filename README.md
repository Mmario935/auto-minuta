# Auto-Minuta

Transcribe en tiempo real tus llamadas (Teams, Meet, Zoom, llamadas desde el PC): graba lo que
suena en el computador (y, si quieres, tu micrófono), lo transcribe localmente con Whisper y
guarda cada transcripción para descargarla en Markdown.

Todo corre en tu equipo: ni el audio ni el texto se envían a servicios externos.

> El plan, las decisiones de diseño y el roadmap están en [docs/PLAN.md](docs/PLAN.md).

## Stack

- **Backend:** Python 3.13 · FastAPI · faster-whisper · WhisperLiveKit (SimulStreaming) ·
  soundcard (WASAPI en Windows, PulseAudio/PipeWire en Linux)
- **Base de datos:** PostgreSQL 18 (en Docker) · SQLAlchemy 2 async · Alembic
- **Frontend:** React 19 · TypeScript · Vite · Tailwind · TanStack Query

## Requisitos

- Windows 10/11, o Linux con PipeWire o PulseAudio.
- Python 3.12 o 3.13. Si tu sistema trae otra versión, basta con tener [uv](https://docs.astral.sh/uv/).
- Node.js 20 o superior.
- Docker (para PostgreSQL). En Windows, Docker Desktop.
- Chrome o Chromium (Firefox aún no está soportado).
- GPU NVIDIA: opcional. Sin ella, Whisper corre en la CPU con un modelo más liviano.

## Instalación

El mismo instalador sirve para los dos sistemas. Desde la raíz del repositorio:

| Windows | Linux |
|---|---|
| `py instalar.py` | `python3 instalar.py` |

Crea el entorno de Python, detecta si hay una GPU NVIDIA para instalar lo que corresponde, genera
`backend/.env` con una clave propia, instala el frontend y descarga el modelo de Whisper. Se puede
repetir (por ejemplo, al bajar cambios): no borra datos ni configuración.

## Uso

Con Docker abierto, desde la raíz del repositorio:

| Windows | Linux |
|---|---|
| `py iniciar.py` | `python3 iniciar.py` |

Enciende la base de datos, aplica las migraciones, levanta el backend y el frontend, y abre el
navegador cuando todo está listo. `Ctrl+C` cierra ambos.

En <http://127.0.0.1:5173>, crea una cuenta y presiona **Grabar**. Usa siempre
`127.0.0.1` y no `localhost`: son sitios distintos para el navegador y no enviaría la sesión.

- El backend tarda unos segundos en arrancar porque carga el modelo de Whisper. Al arrancar, el
  log indica el dispositivo (`cpu` o `cuda`) y el mecanismo de transcripción.
- El texto aparece en gris mientras se habla y se guarda al terminar cada frase. **Pausar**
  detiene la captura; **Finalizar** transcribe lo pendiente y habilita **Descargar .md**.
- Si recargas la página en medio de una grabación, la interfaz la retoma.
- Si en Ajustes eliges que capture el navegador, al **Grabar** Chrome pregunta qué compartir: elige
  **Pantalla completa** y activa el audio del sistema para captar todo lo que suena en el equipo
  (incluida la app de escritorio de Zoom o Teams). Una pestaña capta solo esa pestaña. En pausa no
  se envía audio, aunque Chrome siga mostrando que compartes. Si recargas la página o dejas de
  compartir, la grabación se pausa y al **Reanudar** Chrome vuelve a preguntar. En Linux, Chrome
  normalmente solo comparte el audio de una pestaña: ahí conviene la captura de este equipo.
- Cada usuario ve solo sus transcripciones. La sesión dura 7 días.
- Solo puede haber una grabación a la vez en todo el servidor. Si cierras sesión mientras grabas,
  **la grabación sigue**: vuelve a entrar para finalizarla.

La documentación interactiva de la API está en <http://127.0.0.1:8000/docs> (solo con
`ENVIRONMENT=local` o `staging`).

## Transcripción en vivo

Hay dos mecanismos. Se eligen en **Ajustes → Avanzados → Método de transcripción**:

| Mecanismo | Cómo funciona | Pensado para |
|---|---|---|
| `window` (por defecto) | Cada 2 s vuelve a transcribir la frase en curso, que crece hasta la próxima pausa; el texto en gris puede corregirse mientras crece. Usa faster-whisper | CPU |
| `alignatt` | SimulStreaming (AlignAtt): Whisper escribe cada palabra una sola vez, cuando su atención indica que ya escuchó lo suficiente. Usa faster-whisper para leer el audio y PyTorch para escribir | GPU |
| `auto` | `alignatt` si hay una GPU NVIDIA disponible; si no, `window` | — |

En ambos, los silencios no pasan por Whisper (detector de voz Silero).

### Mediciones

Con el modelo `base` en un Ryzen 5 3500U, sin GPU, transcribiendo dos audios de prueba en
español:

| Mecanismo | Error de palabras | Atraso |
|---|---|---|
| `window` | ~9-12 % | ~3 s |
| `alignatt` | ~14 % | Crece sin parar: hasta varios minutos |

En CPU, `alignatt` no alcanza el tiempo real y el atraso se acumula; por eso `window` es el
valor por defecto.

Tiempo de faster-whisper (el motor de `window`) para transcribir 8 s de audio, en un i5-11400H con
una RTX 3050 de 4 GB:

| Modelo | GPU | CPU |
|---|---|---|
| `base` | 0,16 s | 0,9 s |
| `small` | 0,4 s | 2,6 s |
| `turbo` | 0,9 s | 6,2 s |

En esa GPU `alignatt` va en tiempo real, pero con `turbo` no cabe en 4 GB: usa `small`.

## Ajustes

Se cambian en la app, en **Ajustes**, y se guardan en `backend/data/settings.json`. Son del equipo,
no de cada usuario, y no se pueden cambiar mientras se graba.

- **Básicos:** modelo, GPU o CPU, idioma, vocabulario, salida de audio y micrófono.
- **Avanzados:** quién captura el audio, método de transcripción y sus parámetros.

**Automático** elige el modelo según el equipo: `turbo` con una GPU NVIDIA de 4 GB o más, `small` con
2 GB y `base` en la CPU (con AlignAtt, que ocupa más, hace falta el doble). Si la GPU falla, se usa la
CPU y la app lo avisa.

**Vocabulario** ayuda con lo que Whisper no espera oír en español: títulos en inglés, marcas, nombres
propios o jerga. Por ejemplo, con `Need for Speed, Elden Ring`, el modelo `base` pasa de escribir
"mi For Speed" y "Elen Rin" a escribir los títulos correctos.

### Variables de entorno (`backend/.env`)

Solo lo que es secreto o depende de dónde corre el servidor. `instalar.py` lo crea.

| Variable | Por defecto | Para qué |
|---|---|---|
| `ENVIRONMENT` | `local` | `local`, `staging` o `production`. Fuera de `local`, los ajustes no se pueden cambiar desde la app |
| `DATABASE_URL` | (obligatoria) | Conexión a PostgreSQL. El valor de `.env.example` coincide con `docker-compose.yml` |
| `AUTH_JWT_SECRET` | (obligatoria) | Firma las sesiones. Mínimo 32 caracteres. Si la cambias, todos deben volver a entrar |
| `AUTH_SESSION_DAYS` | `7` | Cuánto dura la sesión |

<details>
<summary>Definir los ajustes con variables (para un servidor)</summary>

Son los valores iniciales: lo que se guarde en Ajustes tiene prioridad.

| Variable | Por defecto | Para qué |
|---|---|---|
| `TRANSCRIPTION_MECHANISM` | `window` | `window`, `alignatt` o `auto` (ver [Transcripción en vivo](#transcripción-en-vivo)) |
| `TRANSCRIPTION_STEP_SECONDS` | (vacío) | Cada cuánto se procesa el audio nuevo. Vacío = 2 s en `window`, 1 s en `alignatt` |
| `TRANSCRIPTION_PAUSE_SECONDS` | `0.5` | Pausa que da por terminada una frase |
| `TRANSCRIPTION_MAX_WINDOW_SECONDS` | `15` | `window`: largo máximo de la frase que se vuelve a transcribir (5 a 28) |
| `TRANSCRIPTION_MAX_LINE_SECONDS` | `20` | `alignatt`: sin pausas, la línea se cierra en el próximo punto |
| `WHISPER_MODEL` | `auto` | `auto`, `tiny`, `base`, `small`, `medium`, `large-v3`, `turbo`. Más grande = más preciso y más lento. En CPU, `small` no alcanza el tiempo real |
| `WHISPER_DEVICE` | `auto` | `auto` usa la GPU NVIDIA si existe; si no, la CPU |
| `WHISPER_LANGUAGE` | `es` | Idioma de la llamada, o `auto` para detectarlo |
| `WHISPER_VOCABULARY` | (vacío) | `window`: nombres, marcas o jerga que debería reconocer, separados por comas |
| `WHISPER_BEAM_SIZE` | `1` | `5` es algo más preciso, pero más lento |
| `WHISPER_COMPUTE_TYPE` | `auto` | `window`: precisión del modelo (`int8`, `float16`, ...) |
| `WHISPER_CPU_THREADS` | `0` | `window`: hilos de CPU para Whisper. `0` = todos |
| `WHISPER_FRAME_THRESHOLD` | `25` | `alignatt`: más alto = espera más antes de escribir cada palabra y se equivoca menos |
| `WHISPER_AUDIO_MAX_SECONDS` | `30` | `alignatt`: audio que Whisper conserva como contexto (5 a 30) |
| `AUDIO_CAPTURE_MODE` | `local` | `local`: el backend graba el audio de este PC (Windows o Linux). `browser`: lo graba Chrome y lo envía al backend |
| `AUDIO_CAPTURE_MICROPHONE` | `false` | `true` mezcla también tu micrófono. Usa audífonos para evitar eco |
| `AUDIO_OUTPUT_DEVICE` | (vacío) | `local`: nombre o parte del nombre de la salida a capturar. Vacío = la predeterminada del sistema |
| `AUDIO_INPUT_DEVICE` | (vacío) | `local`: igual que `AUDIO_OUTPUT_DEVICE`, para el micrófono |

</details>

### GPU NVIDIA

`instalar.py` instala PyTorch y, aparte, las librerías de CUDA 12 que necesita faster-whisper (en
`backend/.venv/cuda12`). Solo hace falta tener el driver de NVIDIA.

## Dónde quedan los datos

- **Transcripciones:** en PostgreSQL, en el volumen `auto-minuta_db_data` de Docker.
  `docker compose down` lo conserva; `docker compose down -v` **borra todos los datos**.
- **Modelos de Whisper:**
  - `window`: `~/.cache/huggingface/hub` (en Windows, `%USERPROFILE%\.cache\huggingface\hub`). Para liberar espacio, borra la carpeta
    `models--Systran--faster-whisper-*` correspondiente.
  - `alignatt`: además usa el modelo original de OpenAI, en `.cache/whisper` de tu carpeta de usuario.

## Herramientas de verificación

Desde `backend/` (en Linux, `.venv/bin/python` en vez de `.venv\Scripts\python`):

```powershell
# Graba 10 s con la configuración de audio actual a un .wav para comprobar la captura
.venv\Scripts\python -m scripts.record_sample 10 muestra.wav

# Transcribe un .wav con faster-whisper y muestra el tiempo que tomó
.venv\Scripts\python -m scripts.transcribe_file muestra.wav
```

## Desarrollo

En Linux, usa `.venv/bin/` en vez de `.venv\Scripts\`.

```powershell
# Backend
cd backend
.venv\Scripts\python -m pytest
.venv\Scripts\ruff check src tests scripts alembic
.venv\Scripts\ruff format src tests scripts alembic

# Al cambiar un models.py: genera la migración, revísala y aplícala
.venv\Scripts\alembic revision --autogenerate -m "add summary table"
.venv\Scripts\alembic upgrade head

# Frontend
cd frontend
npm run lint
npm run build
```

Los tests necesitan PostgreSQL encendido. Usan su propia base (`auto_minuta_test`), que se crea
de nuevo en cada ejecución.

Commits con [Conventional Commits](https://www.conventionalcommits.org/): tipo en inglés,
descripción en español. Ver [docs/PLAN.md §12](docs/PLAN.md#12-convención-de-commits).

## Problemas frecuentes

| Síntoma | Solución |
|---|---|
| `429 Too Many Requests` al descargar el modelo | Hugging Face limita las descargas anónimas. Espera unos minutos y reintenta |
| El texto llega cada vez más atrasado | La CPU no alcanza con el modelo o el mecanismo elegido. En Ajustes, elige el método Ventana y el modelo Base (o Tiny) |
| No se transcribe lo que suena en el PC | La llamada suena por otro dispositivo: elígelo en Ajustes → Salida que se graba |
| Escribe mal nombres, marcas o palabras en inglés | Agrégalos en Ajustes → Vocabulario |
| La app avisa que no pudo usar la tarjeta gráfica | Vuelve a ejecutar `instalar.py`, o elige un modelo más liviano |
| El backend no arranca: `ConnectionRefusedError` | PostgreSQL está apagado. Abre Docker Desktop y ejecuta `docker compose up -d` |
| El backend no arranca: `relation "..." does not exist` | Faltan migraciones: `.venv\Scripts\alembic upgrade head` |
| El backend no arranca: error en `JWT_SECRET` | Falta `AUTH_JWT_SECRET`, o es muy corta, en `backend/.env`. Ejecuta `instalar.py` |
| "No se pudo conectar con el servidor" | El backend no está corriendo, sigue cargando el modelo o abriste `localhost` en vez de `127.0.0.1` |

## Privacidad y consentimiento

Grabar llamadas puede requerir el consentimiento de los participantes según tu país.
La interfaz muestra siempre un indicador de "Grabando"; avisa a los demás antes de empezar.
