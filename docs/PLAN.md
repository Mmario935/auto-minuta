# auto-minuta — Plan de implementación

App web local que graba el audio de una llamada (lo que suena en el PC + el micrófono),
lo transcribe en tiempo real con Whisper y guarda cada transcripción para descargarla en Markdown.

Este documento reúne las decisiones tomadas y el orden de trabajo. Cualquier persona o agente
que retome el proyecto debe leerlo antes de escribir código.

---

## 1. Alcance

### Versión 1 (este plan)
- Botones **Grabar**, **Pausar / Reanudar** y **Finalizar**.
- Captura **local**: el backend graba el audio del sistema (parlantes o audífonos, vía loopback de Windows)
  y el micrófono, y los mezcla.
- Transcripción en tiempo real con **faster-whisper**: modelo `small`, idioma `es`.
- Panel que muestra el texto a medida que llega (WebSocket).
- Cada transcripción se guarda como **JSON** y se puede descargar como **`.md`**.
- Un solo usuario (local fijo). Sin login ni base de datos, pero con la estructura lista para ambos.

### Fuera de alcance por ahora (ver §10, Roadmap)
Modo `browser` (web publicada), selector de modelo, historial con página propia, base de datos,
usuarios y login, resúmenes y chat con un LLM, Electron, soporte para Firefox.

---

## 2. Decisiones técnicas

| Tema | Decisión | Motivo |
|---|---|---|
| Arquitectura | Frontend (React) + Backend (FastAPI), cliente-servidor | Separación clara; el backend se reutiliza en web y Electron |
| Motor de transcripción | `faster-whisper` (SYSTRAN, MIT) | Mismos modelos que Whisper de OpenAI, ~4× más rápido en CPU |
| Modelo por defecto | `base`, `language="es"`, VAD activado, `beam_size=1`, todos los hilos de CPU | En CPU (Ryzen 5 3500U) `small` tarda ~6-7 s por bloque de 5 s y no alcanza el tiempo real; `base` tarda ~2 s |
| Dispositivo | `WHISPER_DEVICE=auto`: CUDA + `float16` si hay GPU NVIDIA, si no CPU + `int8` | Aprovecha la GPU sin configurar nada; AMD no está soportado |
| Captura de audio | Fuente intercambiable (`AudioSource`). V1: `LocalAudioSource` con `soundcard` | Permite agregar el modo `browser` y Electron sin reescribir el pipeline |
| Formato de audio interno | PCM float32, mono, 16 kHz | Lo que espera Whisper |
| Tiempo real | Buffer de ~5 s → transcribir → enviar segmentos por WebSocket | Whisper no hace streaming nativo |
| Persistencia | PostgreSQL con SQLAlchemy 2 async y Alembic (la V1 usaba un `.json` por transcripción) | Datos relacionales, búsqueda de texto en español y `pgvector` para el futuro chat. Electron usará el mismo servidor que la web |
| Exportación | `.md` generado al descargar | Legible, y sirve para los futuros resúmenes |
| Modo de captura | `AUDIO_CAPTURE_MODE=local\|browser` en el `.env` del backend; el front lo consulta en `GET /config` | Una sola fuente de verdad, explícita |
| Guía de backend | `fastapi-best-practices` (en `Proyectos/fastapi-best-practices`) | Estructura por dominio |
| Guía de frontend | `bulletproof-react` (en `Proyectos/bulletproof-react`), versión liviana | Estructura por feature |
| Navegador | Chrome (Firefox se deja para después) | |

### Versiones
- Python **3.13** (si alguna dependencia falla, usar 3.12 solo en este proyecto).
- Node **26**.
- Backend en un `venv` (`backend/.venv`); frontend con `node_modules` local. Nada se instala globalmente.
- La primera ejecución descarga el modelo (~500 MB para `small`) a la caché de Hugging Face del usuario
  (`%USERPROFILE%\.cache\huggingface`). Se documenta en el README por si se quiere borrar.

---

## 3. Estructura del repositorio

```
auto-minuta/
├── backend/
├── frontend/
├── docs/
│   └── PLAN.md
├── README.md
├── LICENSE
└── .gitignore
```

### 3.1 Backend (`fastapi-best-practices`: por dominio)

```
backend/
├── src/
│   ├── audio/
│   │   ├── sources/
│   │   │   ├── base.py           # interfaz AudioSource (start / read / stop)
│   │   │   └── local.py          # LocalAudioSource: loopback de Windows + micrófono
│   │   ├── config.py             # AudioConfig: SAMPLE_RATE, OUTPUT_DEVICE, INPUT_DEVICE, CAPTURE_MODE
│   │   ├── constants.py          # AudioCaptureMode (StrEnum): local / browser
│   │   ├── dependencies.py       # get_audio_source según AUDIO_CAPTURE_MODE
│   │   ├── exceptions.py         # AudioDeviceNotFound, AudioCaptureError
│   │   └── utils.py              # a mono, remuestreo a 16 kHz, mezcla con recorte
│   ├── whisper/
│   │   ├── client.py             # WhisperClient + protocolo Transcriber: carga el modelo, detecta CUDA/CPU
│   │   ├── config.py             # WhisperConfig: MODEL, DEVICE, COMPUTE_TYPE, LANGUAGE, BEAM_SIZE
│   │   └── dependencies.py       # TranscriberDep (el modelo vive en app.state)
│   ├── transcriptions/
│   │   ├── router.py             # endpoints REST + WebSocket
│   │   ├── schemas.py            # Transcription, TranscriptionSegment, respuestas, mensajes WS
│   │   ├── service.py            # lógica de negocio: grabación activa, estados, mensajes en vivo
│   │   ├── models.py             # tablas transcription y transcription_segment
│   │   ├── storage.py            # consultas a Postgres: crear, guardar, obtener, listar
│   │   ├── pipeline.py           # motor en vivo: AudioSource → buffer → Whisper → segmentos
│   │   ├── dependencies.py       # valid_transcription_id, valid_owned_transcription
│   │   ├── constants.py          # TranscriptionStatus (StrEnum): recording / paused / stopped
│   │   ├── config.py             # mecanismo, pausas y tamaños de ventana
│   │   ├── exceptions.py         # TranscriptionNotFound, InvalidTranscriptionState, RecordingInProgress
│   │   └── utils.py              # find_quiet_cut (corte en pausas), to_markdown, export_filename
│   ├── auth/
│   │   ├── router.py             # registro, login, logout y /me
│   │   ├── service.py            # login propio (se elimina al migrar a Auth0 o Cognito)
│   │   ├── utils.py              # hash de contraseñas (argon2) y JWT de la sesión
│   │   ├── config.py             # JWT_SECRET, SESSION_DAYS
│   │   ├── exceptions.py         # NotAuthenticated, InvalidCredentials, UsernameTaken
│   │   ├── constants.py          # SESSION_COOKIE
│   │   ├── models.py             # tablas app_user y auth_credential
│   │   ├── dependencies.py       # get_current_user: usuario según la cookie de sesión
│   │   └── schemas.py            # User
│   ├── api.py                    # APIRouter("/api/v1") que monta todos los routers
│   ├── router.py                 # GET /config (configuración pública, global)
│   ├── schemas.py                # AppConfigResponse
│   ├── dependencies.py           # valid_websocket_origin
│   ├── config.py                 # Config global: ENVIRONMENT, HOST, PORT, CORS_ORIGINS
│   ├── constants.py              # Environment (StrEnum)
│   ├── exceptions.py             # excepciones base + handlers (mensajes limpios)
│   ├── database.py               # motor, sesiones y get_db
│   ├── models.py                 # Base (tablas) y CustomModel (Pydantic, fechas con zona horaria)
│   └── main.py                   # crea la app, lifespan (carga Whisper), CORS, monta api.py
├── tests/
│   ├── conftest.py               # cliente async (httpx + ASGITransport), fakes por dependency_overrides
│   ├── audio/
│   └── transcriptions/
├── scripts/
│   ├── record_sample.py          # graba 10 s con LocalAudioSource a un .wav (verificar captura)
│   └── transcribe_file.py        # transcribe un .wav con WhisperClient (verificar Whisper)
├── alembic/                      # migraciones
├── alembic.ini
├── requirements/
│   ├── base.txt                  # fastapi, uvicorn[standard], pydantic-settings, faster-whisper, soundcard, numpy
│   └── dev.txt                   # -r base.txt, pytest, pytest-asyncio, httpx, ruff
├── .env.example
└── pyproject.toml                # configuración de ruff y pytest
```

Para más adelante (no se crean ahora): `src/llm/client.py`, `src/summaries/`, `src/chat/`.

### 3.2 Frontend (`bulletproof-react`: por feature, versión liviana)

```
frontend/src/
├── app/
│   ├── app.tsx
│   ├── provider.tsx              # QueryClientProvider (+ ErrorBoundary)
│   ├── router.tsx                # react-router
│   └── routes/
│       └── recorder.tsx          # única página en V1
├── components/
│   ├── ui/button.tsx, ui/alert.tsx
│   ├── errors/error-boundary.tsx
│   └── layouts/main-layout.tsx
├── config/
│   └── env.ts                    # VITE_API_URL (solo valores públicos)
├── features/
│   └── transcriptions/
│       ├── api/
│       │   ├── get-app-config.ts
│       │   ├── create-transcription.ts
│       │   ├── pause-transcription.ts
│       │   ├── resume-transcription.ts
│       │   ├── stop-transcription.ts
│       │   ├── get-transcriptions.ts    # historial: retoma la grabación activa al recargar
│       │   └── export-transcription.ts
│       ├── components/
│       │   ├── recorder-controls.tsx    # Grabar / Pausar-Reanudar / Finalizar
│       │   ├── transcript-panel.tsx     # texto en vivo con autoscroll
│       │   ├── status-badge.tsx         # indicador "Grabando" bien visible
│       │   ├── download-button.tsx      # descarga .md
│       │   └── transcription-recorder.tsx  # compone todo lo anterior
│       ├── hooks/
│       │   └── use-transcript-stream.ts # WebSocket
│       ├── types/index.ts
│       └── utils/format-timestamp.ts
├── lib/
│   ├── api-client.ts             # axios con baseURL y manejo de errores
│   └── react-query.ts
└── main.tsx
```

Stack: Vite + React + TypeScript (strict) + Tailwind + TanStack Query + react-router + axios.
Archivos en `kebab-case`, imports con `@/`. Linter: **oxlint** (el que trae hoy la plantilla de Vite,
ya que typescript-eslint aún no soporta TypeScript 7) con `no-restricted-imports` para el flujo
`shared → features → app` y para impedir imports entre features (ver `.oxlintrc.json`). Sin Zustand, MSW, Storybook ni Playwright en V1.

---

## 4. API (`/api/v1`)

| Método | Ruta | Respuesta | Descripción |
|---|---|---|---|
| `GET` | `/config` | `200` `{ audio_capture_mode, whisper_model, device }` | Configuración pública para el front |
| `POST` | `/transcriptions` | `201` `Transcription` · `409` si ya hay una grabación activa | Crea la transcripción y empieza a grabar |
| `GET` | `/transcriptions` | `200` `list[TranscriptionSummary]` | Historial del usuario (sin segmentos) |
| `GET` | `/transcriptions/{transcription_id}` | `200` `Transcription` · `404` | Detalle con segmentos |
| `POST` | `/transcriptions/{transcription_id}/pause` | `200` · `409` si no está grabando | Pausa |
| `POST` | `/transcriptions/{transcription_id}/resume` | `200` · `409` si no está pausada | Reanuda |
| `POST` | `/transcriptions/{transcription_id}/stop` | `200` · `409` si ya terminó | Procesa el buffer restante, finaliza y guarda |
| `GET` | `/transcriptions/{transcription_id}/export` | `200` `text/markdown` (adjunto) | Descarga `.md` |
| `WS` | `/transcriptions/{transcription_id}/stream` | mensajes JSON | Texto en vivo |

| `POST` | `/auth/register` | `201` `User` · `409` si el usuario existe | Crea la cuenta e inicia sesión |
| `POST` | `/auth/login` | `200` `User` · `401` | Inicia sesión |
| `POST` | `/auth/logout` | `204` | Borra la cookie de sesión |
| `GET` | `/auth/me` | `200` `User` · `401` | Usuario con la sesión iniciada |

La sesión es un JWT en una cookie `HttpOnly` y `SameSite=Lax`: la descarga del `.md` y el WebSocket
no permiten agregar un encabezado, pero sí envían cookies. No se renueva ni se puede revocar antes
de que venza (7 días).

Todas las rutas de transcripciones usan `CurrentUser` (de `auth.dependencies`) y `valid_owned_transcription`,
que comprueba que la transcripción exista y pertenezca al usuario (si no, `404`).

### Mensajes del WebSocket (servidor → cliente)
```json
{ "type": "segment", "data": { "start_seconds": 4.2, "end_seconds": 9.8, "text": "..." } }
{ "type": "status",  "data": { "status": "paused" } }
{ "type": "error",   "data": { "code": "AUDIO_DEVICE_NOT_FOUND", "message": "..." } }
```
Al conectarse, el servidor envía primero los segmentos que ya existían, para que el panel se
recupere si se recarga la página.

---

## 5. Modelo de datos

Tablas en singular, `snake_case` y con sufijo `_at` en las fechas. Todas las claves foráneas borran
en cascada.

```
app_user                         # "user" es palabra reservada en Postgres
  id              UUID
  username        str            # único
  created_at      datetime (UTC)

auth_credential                  # login propio: se elimina al migrar a Auth0 o Cognito
  user_id         UUID → app_user
  password_hash   str

transcription
  id              UUID
  user_id         UUID → app_user
  title           str            # "Reunión 11-12-2026 10:30"
  status          recording | paused | stopped
  language        str            # "es"
  model           str            # "small"
  started_at      datetime (UTC)
  ended_at        datetime | null
  duration_seconds float         # tiempo grabado sin contar pausas

transcription_segment
  id               UUID
  transcription_id UUID → transcription
  position         int           # orden dentro de la transcripción
  start_seconds    float
  end_seconds      float
  text             str
```

Durante la grabación, cada guardado inserta solo los segmentos que la base aún no tiene. Si uno
falla, el siguiente incluye lo pendiente.

Para los resúmenes se agregará `summary` (`id`, `transcription_id`, `status`, `content`, `model`,
`created_at`), con varios resúmenes posibles por transcripción.

### Exportación Markdown
```markdown
# Reunión 11-12-2026 10:30

- **Inicio:** 11-12-2026 10:30
- **Duración:** 35 min
- **Modelo:** small (es)

---

**[00:00]** Hola, ¿me escuchan?

**[00:04]** Sí, perfecto, partamos.
```

---

## 6. Pipeline en vivo

```
LocalAudioSource                     TranscriptionPipeline (hilo dedicado)            asyncio (FastAPI)
┌──────────────────────┐   cola    ┌──────────────────────────────────┐   call_soon_   ┌───────────────────┐
│ hilo loopback ─┐     │ ───────→  │ acumula ~CHUNK_SECONDS de audio  │  threadsafe    │ service: guarda   │
│ hilo micrófono ┴ mix │  PCM 16k  │ whisper.transcribe(vad_filter)   │ ────────────→  │ broadcast a los   │
└──────────────────────┘           │ ajusta tiempos con el offset     │                │ WebSockets        │
                                   └──────────────────────────────────┘                └───────────────────┘
```

- **Solo una grabación activa a la vez** (un micrófono, un usuario): un segundo `POST` responde `409`.
- **Concurrencia:** Whisper corre en un hilo dedicado, nunca en el event loop. CTranslate2 trabaja en C++
  y libera el GIL, así que no bloquea FastAPI. La guía recomienda un worker aparte (Celery) para trabajo
  de CPU; con un solo usuario local es innecesario, y la desviación queda anotada aquí a propósito.
- **Continuidad:** el texto del bloque anterior se pasa como `initial_prompt` para que Whisper mantenga
  el contexto entre bloques.
- **Pausa:** se detiene la captura y se descarta lo que entre. El offset de tiempo no avanza.
- **Finalizar:** se transcribe lo que quede en el buffer, se marca `stopped`, se guarda y se cierran los WebSockets.
- **Carga del modelo:** una sola vez en el `lifespan` de FastAPI, compartido por toda la app.
- **Detección de dispositivo:** `ctranslate2.get_cuda_device_count() > 0` → `cuda/float16`, si no `cpu/int8`.
  Se registra en el log al arrancar y se expone en `GET /config`.

---

## 7. Configuración (`backend/.env.example`)

```ini
# --- General ---
ENVIRONMENT=local                 # local | staging | production
HOST=127.0.0.1                    # NUNCA 0.0.0.0 en local: expondría el micrófono a la red
PORT=8000
CORS_ORIGINS=["http://127.0.0.1:5173"]   # mismo host que la API, para que viaje la cookie

# --- Base de datos ---
DATABASE_URL=postgresql+asyncpg://auto_minuta:auto_minuta@127.0.0.1:5432/auto_minuta

# --- Auth ---
AUTH_JWT_SECRET=                  # obligatoria, generada al azar
AUTH_SESSION_DAYS=7

# --- Audio ---
AUDIO_CAPTURE_MODE=local          # local = graba este PC (solo Windows) | browser = graba Chrome
AUDIO_OUTPUT_DEVICE=              # vacío = salida predeterminada de Windows
AUDIO_INPUT_DEVICE=               # vacío = micrófono predeterminado

# --- Whisper ---
WHISPER_MODEL=small               # tiny | base | small | medium | large-v3 | turbo
WHISPER_DEVICE=auto               # auto | cpu | cuda
WHISPER_COMPUTE_TYPE=auto         # auto | int8 | float16 | ...
WHISPER_LANGUAGE=es

# --- Transcripciones ---
TRANSCRIPTION_CHUNK_SECONDS=5
```

`frontend/.env.example`:
```ini
VITE_API_URL=http://127.0.0.1:8000/api/v1   # solo valores públicos: todo lo VITE_ queda visible en el navegador
```

Validación al arrancar: si `ENVIRONMENT=production` y `AUDIO_CAPTURE_MODE=local`, el backend
**no arranca** y muestra un error claro.

---

## 8. Seguridad

**Desde la V1**
- [x] `.env` en `.gitignore`; al repositorio solo se sube `.env.example` con valores de ejemplo.
- [x] Configuración leída con `pydantic-settings`; nada de valores sensibles escritos en el código.
- [x] Frontend sin secretos (todo `VITE_*` es público).
- [x] Backend escuchando solo en `127.0.0.1`.
- [x] CORS restringido a los orígenes del front, nunca `*`.
- [x] El WebSocket valida el encabezado `Origin` contra `CORS_ORIGINS`, porque CORS no protege WebSockets.
- [x] `/docs` y `/openapi.json` solo con `ENVIRONMENT` en `local` o `staging`.
- [x] Respuestas de error limpias: sin trazas ni rutas internas.
- [x] IDs UUID y validación de pertenencia (`valid_owned_transcription`).
- [x] PostgreSQL escuchando solo en `127.0.0.1`; las transcripciones nunca salen del PC.
- [x] Indicador visible de "Grabando" en la interfaz.
- [x] Dependencias con versión fijada en `requirements/*.txt` y `package-lock.json`.

**Con usuarios**
- [x] JWT (PyJWT) en cookie `HttpOnly` + `SameSite`, y `Secure` fuera de `ENVIRONMENT=local`.
- [x] Contraseñas con argon2; el login no revela si falló el usuario o la contraseña.

**Antes de publicar la app** (roadmap)
Límite de intentos de login, HTTPS y `wss://`, `pip-audit` y `npm audit` en CI.

> Aviso: grabar llamadas puede requerir el consentimiento de los participantes según el país.

---

## 9. Fases de implementación

Cada fase termina con algo verificable y su propio commit.

### Fase 0 — Base del repositorio
- [x] `.gitignore` (Python, Node, `.env`, `.venv/`, `node_modules/`, `backend/data/`, `*.wav`).
- [x] `README.md` con descripción, requisitos y cómo correr (se completa en la Fase 7).
- [x] Este `docs/PLAN.md`.

**Listo cuando:** el repo tiene la base y `git status` no muestra archivos sensibles.

### Fase 1 — Esqueleto del backend
- [x] `python -m venv .venv`; `requirements/base.txt` y `dev.txt` con versiones fijadas.
- [x] `src/config.py`, `constants.py`, `models.py` (`CustomModel`), `exceptions.py`.
- [x] `src/main.py` (lifespan vacío, CORS, `/docs` según el entorno) y `src/api.py`.
- [x] `GET /api/v1/config`.
- [x] `pyproject.toml` con ruff y pytest; `tests/conftest.py` con cliente async.
- [x] Test de `/config`.

**Listo cuando:** `uvicorn src.main:app --host 127.0.0.1` arranca, `/api/v1/config` responde,
y `pytest` y `ruff check` pasan.

### Fase 2 — Whisper
- [x] `src/whisper/config.py` y `client.py` (detección CUDA/CPU, `transcribe(pcm) -> list[segment]`).
- [x] Carga del modelo en el `lifespan`.
- [x] `scripts/transcribe_file.py`.

**Listo cuando:** el script transcribe un `.wav` en español correctamente y el log muestra el dispositivo usado.

### Fase 3 — Captura de audio local
- [x] `src/audio/sources/base.py` (interfaz `AudioSource`).
- [x] `src/audio/sources/local.py` con `soundcard`: un hilo para el loopback, otro para el micrófono,
      mezcla en `utils.py`.
- [x] Manejo del silencio en el loopback: WASAPI no entrega muestras cuando nada suena,
      así que se rellena con ceros para no desalinear la mezcla.
- [x] `scripts/record_sample.py`.
- [x] Tests unitarios de `utils.py` (mezcla, remuestreo).

**Listo cuando:** con un video sonando en audífonos **y** hablando al micrófono, el `.wav` de 10 s
contiene ambas cosas. Hay que probarlo también con parlantes.

### Fase 4 — Dominio `transcriptions`
- [x] `auth/dependencies.py` (`get_current_user` → usuario `local`) y `auth/schemas.py`.
- [x] `constants.py`, `exceptions.py`, `schemas.py`, `config.py`.
- [x] `service.py`: crear, obtener, listar, agregar segmentos y finalizar, con escritura JSON atómica.
- [x] `pipeline.py`: hilo de transcripción, pausa/reanudar/finalizar, puente al event loop.
- [x] `dependencies.py`: `valid_owned_transcription`.
- [x] `router.py`: los endpoints de §4 más el WebSocket con validación de `Origin`.
- [x] `utils.py`: `to_markdown` y `find_quiet_cut`.
- [x] Tests con un `FakeAudioSource` y un `FakeWhisperClient` inyectados por `dependency_overrides`
      (sin micrófono ni modelo real): flujo completo, `409`, `404` y exportación.

**Listo cuando:** desde `/docs` se puede crear, pausar, reanudar y finalizar una transcripción real,
y el JSON y el `.md` quedan correctos. Los tests pasan.

### Fase 5 — Esqueleto del frontend
- [x] `npm create vite@latest frontend -- --template react-ts`.
- [x] Tailwind, TanStack Query, react-router, axios; alias `@/`; TypeScript strict.
- [x] Linter con restricciones de imports (bulletproof), con oxlint en vez de ESLint.
- [x] `app/`, `config/env.ts`, `lib/api-client.ts`, `lib/react-query.ts`, `main-layout.tsx`, `ui/button.tsx`.
- [x] `.env.example`.

**Listo cuando:** `npm run dev` muestra el layout vacío y `npm run lint` y `npm run build` pasan.

### Fase 6 — Feature `transcriptions` en el front
- [x] Tipos y llamadas en `api/` con sus hooks de React Query.
- [x] `use-transcript-stream.ts`: conexión, reconexión simple y cierre al finalizar.
- [x] `recorder-controls.tsx` con los estados correctos de los botones:
      inactivo → [Grabar]; grabando → [Pausar] [Finalizar]; pausado → [Reanudar] [Finalizar].
- [x] `transcript-panel.tsx` con autoscroll; `status-badge.tsx`; `download-button.tsx`.
- [x] Mensajes de error visibles (backend apagado, dispositivo no encontrado, `409`).

**Listo cuando:** desde el navegador se graba, se ve el texto en vivo, se pausa, se finaliza y se descarga el `.md`.

### Fase 7 — Prueba real y cierre
- [ ] Llamada real de Teams o Meet de 10 minutos o más, con audífonos y con parlantes.
- [ ] Medir el retraso y ajustar `TRANSCRIPTION_CHUNK_SECONDS` o el modelo si se acumula.
- [x] README completo: requisitos, instalación, cómo correr ambos lados, dónde se guardan los datos,
      cómo borrar la caché del modelo y cómo activar la GPU NVIDIA.
- [x] Revisar la checklist de seguridad (§8).

**Listo cuando:** una llamada completa queda transcrita y descargada sin errores.

---

## 10. Roadmap (después de la V1)

1. ~~**Mejor corte de bloques**~~: hecho en la V1. Se corta en el punto más silencioso del último
   1,5 s de cada bloque. Mejora posible: usar el VAD de Silero para detectar las pausas.
2. **Selector de modelo** en la interfaz (`GET /config` ya expone el modelo actual).
3. **Página de historial** (`app/routes/history.tsx`) usando `GET /transcriptions`.
4. ~~**Base de datos**~~: hecho. PostgreSQL + SQLAlchemy async + Alembic (ver §5).
5. ~~**Usuarios y login**~~: hecho, con login propio (ver §4). Al migrar a Auth0 o Cognito,
   `get_current_user` valida el JWT de ellos, `app_user` gana `external_id` y se eliminan
   `auth_credential` y el login propio.
6. **LLM local (Ollama):** dominios `llm/`, `summaries/` y `chat/` (resumen y preguntas sobre la transcripción).
7. ~~**Modo `browser`**~~: hecho. `BrowserAudioSource` + hook `use-browser-audio.ts` (`getDisplayMedia` +
   `getUserMedia`, AudioWorklet → PCM int16 16 kHz → WebSocket `/transcriptions/{id}/audio`).
8. **Electron:** usa el modo `browser` con captura loopback sin diálogo.
9. **Firefox.**

---

## 11. Riesgos conocidos

| Riesgo | Mitigación |
|---|---|
| Alguna dependencia sin soporte para Python 3.13 | Crear el `venv` con Python 3.12 |
| La CPU no alcanza el tiempo real con `small` | Bajar a `base`, o subir `CHUNK_SECONDS` |
| Loopback sin muestras durante el silencio | Rellenar con ceros (Fase 3) |
| Teams usa un dispositivo de salida distinto al predeterminado | `AUDIO_OUTPUT_DEVICE` en el `.env` |
| Alucinaciones de Whisper en el silencio ("Gracias por ver el video") | VAD activado y descartar segmentos con baja probabilidad de voz |
| Bloques que cortan palabras | Corte en el punto más silencioso + `initial_prompt` con el contexto previo. En habla muy continua aún puede repetirse una palabra en el borde |

---

## 11.1 Estado y notas de implementación

Fases 0 a 6 implementadas y verificadas. De la Fase 7 falta solo la prueba con una llamada real.

- **Verificado:** captura del loopback reproduciendo audio por los parlantes; transcripción de
  punta a punta en Chrome (grabar, pausar, reanudar, finalizar, descargar `.md`); WebSocket
  rechaza orígenes ajenos; 38 tests del backend.
- **Rendimiento medido** (Ryzen 5 3500U, CPU, `int8`, 8 hilos), con un monólogo de 58 s por los parlantes:
  - `small` en bloques de 5 s: ~6-7 s por bloque → el atraso crece sin fin. Whisper procesa cada
    llamada como una ventana de 30 s, así que los bloques cortos no son proporcionalmente más baratos.
  - `base` en bloques de 5 s: ~2 s por bloque → texto continuo, atraso estable de ~3,8 s, 94% de
    las palabras del texto original (`small`: 96%).
  - Si el procesamiento se atrasa, el siguiente bloque junta todo lo acumulado (hasta 25 s), lo que
    es mucho más rápido que procesarlo de a 5 s: el pipeline se pone al día solo.
  - Se eliminan los "..." que Whisper agrega cuando un bloque corta una frase.
- **Desviaciones respecto del plan original:**
  - `transcriptions/storage.py` separa *dónde* se guardan los datos de la lógica de negocio
    (`service.py`). Abre sus propias sesiones en vez de usar `get_db`, porque durante una
    grabación se guarda en segundo plano, fuera de cualquier petición.
  - `GET /config` vive en `src/router.py` (es global, no de un dominio).
  - `oxlint` en lugar de ESLint (ver §3.2).
  - El front usa `get-transcriptions.ts` (lista) en vez de `get-transcription.ts`, para retomar
    una grabación activa al recargar la página.
  - El cliente de Whisper intenta primero el modelo en caché local, para no consultar
    Hugging Face (que limita con `429`) en cada arranque.
  - `scripts/transcribe_file.py` lee `.wav` con la librería estándar: `faster_whisper.decode_audio`
    es incompatible con `av` 19.

---

## 12. Convención de commits

[Conventional Commits](https://www.conventionalcommits.org/): el tipo en inglés y la descripción en español.

```
tipo(alcance): descripción en español
```

- **tipo**: `feat` (funcionalidad nueva), `fix` (corrección), `docs` (documentación), `test` (tests),
  `refactor` (cambio sin alterar el comportamiento), `chore` (mantenimiento o configuración),
  `build` (dependencias o build), `style` (formato), `perf` (rendimiento), `ci` (integración continua).
- **alcance**: el dominio, carpeta o aspecto que se edita (`backend`, `whisper`, `audio`, `transcriptions`, `ui`…).
- **descripción**: en presente ("agrega", no "agregado"), en minúscula, sin punto final, de 72 caracteres o menos.

Flujo de ramas: el trabajo se hace en ramas `feat/...`, que se integran a `dev` y luego a `main`.
Cada fase termina con al menos un commit.
Las fases grandes se pueden dividir en varios commits, cada uno con su propio alcance.

| Fase | Commit(s) |
|---|---|
| — | `docs(plan): agrega plan de implementación de auto-minuta` |
| 0 | `chore(repo): agrega .gitignore y README inicial` |
| 1 | `feat(backend): crea esqueleto de FastAPI con configuración y endpoint /config` |
| 2 | `feat(whisper): agrega cliente de faster-whisper con detección de GPU` |
| 3 | `feat(audio): agrega captura local del audio del sistema y del micrófono` |
| 4 | `feat(auth): agrega usuario local como dependencia de autenticación` |
|   | `feat(transcriptions): agrega grabación y transcripción en vivo por websocket` |
|   | `feat(transcriptions): agrega exportación de transcripciones a markdown` |
|   | `test(transcriptions): agrega tests del flujo completo con fakes` |
| 5 | `feat(frontend): crea esqueleto de React con Vite, Tailwind y React Query` |
| 6 | `feat(ui): agrega controles de grabación y panel de transcripción en vivo` |
|   | `feat(ui): agrega descarga de la transcripción en markdown` |
| 7 | `docs(readme): completa instrucciones de instalación y uso` |
|   | `fix(…)` / `perf(…)` según lo que aparezca en la prueba real |
