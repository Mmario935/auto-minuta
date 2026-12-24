import type { Option } from '@/components/ui/field'

export const MODELS: Option[] = [
  { value: 'auto', label: 'Automático (recomendado)' },
  { value: 'tiny', label: 'Tiny: el más rápido y el menos preciso' },
  { value: 'base', label: 'Base: para equipos sin GPU' },
  { value: 'small', label: 'Small: equilibrado, con GPU' },
  { value: 'medium', label: 'Medium: preciso, con GPU' },
  { value: 'turbo', label: 'Turbo: muy preciso y rápido, con GPU de 4 GB o más' },
  { value: 'large-v3', label: 'Large v3: el más preciso y el más pesado' },
]

export const LANGUAGES: Option[] = [
  { value: 'es', label: 'Español' },
  { value: 'auto', label: 'Detectar automáticamente' },
  { value: 'en', label: 'Inglés' },
  { value: 'pt', label: 'Portugués' },
  { value: 'fr', label: 'Francés' },
  { value: 'de', label: 'Alemán' },
  { value: 'it', label: 'Italiano' },
  { value: 'ca', label: 'Catalán' },
]

export const CAPTURE_MODES: Option[] = [
  { value: 'local', label: 'Este equipo (Windows y Linux)' },
  { value: 'browser', label: 'El navegador (compartiendo pantalla o pestaña)' },
]

export const MECHANISMS: Option[] = [
  { value: 'window', label: 'Ventana: corrige la frase mientras escuchas' },
  { value: 'alignatt', label: 'AlignAtt: escribe cada palabra una sola vez (GPU)' },
  { value: 'auto', label: 'Automático: AlignAtt con GPU, Ventana sin ella' },
]

export const COMPUTE_TYPES: Option[] = [
  { value: 'auto', label: 'Automática' },
  { value: 'int8', label: 'int8: menos memoria' },
  { value: 'int8_float16', label: 'int8_float16: menos memoria, solo GPU' },
  { value: 'float16', label: 'float16: solo GPU' },
  { value: 'float32', label: 'float32: máxima precisión' },
]
