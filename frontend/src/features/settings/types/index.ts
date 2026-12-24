export type Mechanism = 'window' | 'alignatt' | 'auto'

export type AppSettings = {
  model: string
  device: 'auto' | 'cpu' | 'cuda'
  language: string
  vocabulary: string
  capture_microphone: boolean
  output_device: string | null
  input_device: string | null
  capture_mode: 'local' | 'browser'
  mechanism: Mechanism
  beam_size: number
  compute_type: string
  cpu_threads: number
  step_seconds: number | null
  pause_seconds: number
  max_window_seconds: number
  max_line_seconds: number
  frame_threshold: number
  audio_max_seconds: number
}

export type SettingsData = {
  editable: boolean
  values: AppSettings
  defaults: AppSettings
  /** Lo que se está usando, una vez resueltos los valores "auto". */
  engine: { model: string; device: string; mechanism: Mechanism; warning: string | null }
  gpu: { name: string; memory_mb: number } | null
  output_devices: string[]
  input_devices: string[]
}
