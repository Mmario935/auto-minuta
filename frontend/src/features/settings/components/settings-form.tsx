import { useState, type FormEvent, type ReactNode } from 'react'
import { useNavigate } from 'react-router'

import { Alert } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { CheckboxField, NumberField, SelectField, TextAreaField } from '@/components/ui/field'

import { useUpdateSettings } from '../api/update-settings'
import type { AppSettings, SettingsData } from '../types'

import { CAPTURE_MODES, COMPUTE_TYPES, LANGUAGES, MECHANISMS, MODELS } from './options'

const toOptions = (names: string[]) => names.map((name) => ({ value: name, label: name }))

const Section = ({ title, children }: { title: string; children: ReactNode }) => (
  <fieldset className="flex flex-col gap-4">
    <legend className="mb-3 text-sm font-semibold text-slate-900">{title}</legend>
    {children}
  </fieldset>
)

export const SettingsForm = ({ data }: { data: SettingsData }) => {
  const [draft, setDraft] = useState<AppSettings>(data.values)
  // Cambia al restablecer: vuelve a crear los campos, que guardan el texto que se escribió.
  const [version, setVersion] = useState(0)
  const [advancedOpen, setAdvancedOpen] = useState(false)
  const update = useUpdateSettings()
  const navigate = useNavigate()
  const goBack = () => navigate('/')

  const set = <Key extends keyof AppSettings>(key: Key, value: AppSettings[Key]) => {
    update.reset()
    setDraft((current) => ({ ...current, [key]: value }))
  }
  // Un campo vacío obligatorio no llega a enviarse: lo impide la validación del formulario.
  const setNumber = (key: keyof AppSettings) => (value: number | null) => set(key, value as never)

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    // Sin cambios no hay nada que aplicar: se evita recargar el modelo.
    if (isDirty) update.mutate(draft, { onSuccess: goBack })
    else goBack()
  }
  const handleRestore = () => {
    update.reset()
    setDraft(data.defaults)
    setVersion((current) => current + 1)
  }

  const isDirty = JSON.stringify(draft) !== JSON.stringify(data.values)
  const isLocal = draft.capture_mode === 'local'
  const usesWindow = draft.mechanism !== 'alignatt'
  const usesAlignAtt = draft.mechanism !== 'window'

  return (
    <form
      onSubmit={handleSubmit}
      // Si el dato inválido está en la sección cerrada, el navegador no podría señalarlo.
      onInvalidCapture={() => setAdvancedOpen(true)}
      className="flex flex-col gap-6"
    >
      <fieldset disabled={!data.editable || update.isPending} className="flex flex-col gap-6">
        <div key={version} className="flex flex-col gap-6">
          <section className="flex flex-col gap-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h3 className="text-base font-semibold">Ajustes básicos</h3>

            <Section title="Transcripción">
              <SelectField
                label="Modelo"
                hint="Más preciso también es más lento. La primera vez que uses uno se descarga (hasta 3 GB)."
                value={draft.model}
                options={MODELS}
                onChange={(value) => set('model', value)}
              />
              <SelectField
                label="Procesar con"
                hint={
                  data.gpu
                    ? `Detectada: ${data.gpu.name} (${(data.gpu.memory_mb / 1024).toFixed(0)} GB).`
                    : 'No se detectó una tarjeta NVIDIA: se usa el procesador.'
                }
                value={draft.device}
                options={[
                  { value: 'auto', label: 'Automático (recomendado)' },
                  { value: 'cuda', label: 'Tarjeta gráfica NVIDIA (GPU)' },
                  { value: 'cpu', label: 'Procesador (CPU)' },
                ]}
                onChange={(value) => set('device', value as AppSettings['device'])}
              />
              <SelectField
                label="Idioma"
                hint="Si sabes en qué idioma se habla, elígelo: la detección puede fallar en frases cortas."
                value={draft.language}
                options={LANGUAGES}
                onChange={(value) => set('language', value)}
              />
              <TextAreaField
                label="Vocabulario"
                hint={
                  draft.mechanism === 'alignatt'
                    ? 'El método AlignAtt no usa el vocabulario: elige Ventana en los ajustes avanzados.'
                    : 'Nombres, marcas, jerga o palabras en otro idioma que suelen aparecer, separados por comas.'
                }
                placeholder="Need for Speed, hostia, Kubernetes"
                maxLength={500}
                value={draft.vocabulary}
                onChange={(value) => set('vocabulary', value)}
              />
            </Section>

            <Section title="Audio">
              {isLocal && (
                <SelectField
                  label="Salida que se graba"
                  hint="Elige la salida por la que suena la llamada, si no es la predeterminada."
                  value={draft.output_device ?? ''}
                  options={[{ value: '', label: 'Predeterminada del sistema' }, ...toOptions(data.output_devices)]}
                  onChange={(value) => set('output_device', value || null)}
                />
              )}
              <CheckboxField
                label="Grabar también mi micrófono"
                hint="Usa audífonos: con parlantes, el micrófono vuelve a captar la llamada y se produce eco."
                checked={draft.capture_microphone}
                onChange={(checked) => set('capture_microphone', checked)}
              />
              {isLocal && draft.capture_microphone && (
                <SelectField
                  label="Micrófono"
                  value={draft.input_device ?? ''}
                  options={[{ value: '', label: 'Predeterminado del sistema' }, ...toOptions(data.input_devices)]}
                  onChange={(value) => set('input_device', value || null)}
                />
              )}
            </Section>
          </section>

          <details
            open={advancedOpen}
            onToggle={(event) => setAdvancedOpen(event.currentTarget.open)}
            className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <summary className="cursor-pointer text-base font-semibold">Ajustes avanzados</summary>
            <p className="mt-2 mb-6 text-sm text-slate-500">
              Los valores iniciales sirven para la mayoría de los equipos.
            </p>
            <div className="grid gap-5 sm:grid-cols-2">
              <SelectField
                label="Quién captura el audio"
                value={draft.capture_mode}
                options={CAPTURE_MODES}
                onChange={(value) => set('capture_mode', value as AppSettings['capture_mode'])}
              />
              <SelectField
                label="Método de transcripción"
                value={draft.mechanism}
                options={MECHANISMS}
                onChange={(value) => set('mechanism', value as AppSettings['mechanism'])}
              />
              <NumberField
                label="Actualizar cada (segundos)"
                hint="Más bajo se siente más inmediato, pero exige más al equipo."
                placeholder="Automático"
                value={draft.step_seconds}
                min={0.5}
                max={5}
                step={0.1}
                onChange={setNumber('step_seconds')}
              />
              <NumberField
                label="Pausa que cierra una frase (segundos)"
                value={draft.pause_seconds}
                min={0.1}
                max={5}
                step={0.1}
                onChange={setNumber('pause_seconds')}
              />
              <NumberField
                label="Alternativas por palabra (beam size)"
                hint="1 es lo más rápido; 5 es algo más preciso."
                value={draft.beam_size}
                min={1}
                max={10}
                step={1}
                onChange={setNumber('beam_size')}
              />
              {usesWindow && (
                <>
                  <NumberField
                    label="Ventana: duración máxima de una frase (segundos)"
                    value={draft.max_window_seconds}
                    min={5}
                    max={28}
                    step={0.5}
                    onChange={setNumber('max_window_seconds')}
                  />
                  <SelectField
                    label="Ventana: precisión numérica"
                    value={draft.compute_type}
                    options={COMPUTE_TYPES}
                    onChange={(value) => set('compute_type', value)}
                  />
                  <NumberField
                    label="Ventana: hilos del procesador"
                    hint="0 usa todos. Solo cuenta si se transcribe con la CPU."
                    value={draft.cpu_threads}
                    min={0}
                    max={256}
                    step={1}
                    onChange={setNumber('cpu_threads')}
                  />
                </>
              )}
              {usesAlignAtt && (
                <>
                  <NumberField
                    label="AlignAtt: duración máxima de una línea (segundos)"
                    value={draft.max_line_seconds}
                    min={5}
                    max={120}
                    step={0.5}
                    onChange={setNumber('max_line_seconds')}
                  />
                  <NumberField
                    label="AlignAtt: espera antes de escribir (cuadros de 20 ms)"
                    hint="Más alto se equivoca menos, pero tarda más en aparecer."
                    value={draft.frame_threshold}
                    min={1}
                    max={500}
                    step={1}
                    onChange={setNumber('frame_threshold')}
                  />
                  <NumberField
                    label="AlignAtt: audio que recuerda (segundos)"
                    value={draft.audio_max_seconds}
                    min={5}
                    max={30}
                    step={0.5}
                    onChange={setNumber('audio_max_seconds')}
                  />
                </>
              )}
            </div>
          </details>
        </div>
      </fieldset>

      {update.isError && <Alert>{update.error.message}</Alert>}
      {update.isPending && (
        <p className="text-sm text-slate-500" role="status">
          Aplicando los ajustes… Si el modelo es nuevo hay que descargarlo, y puede tardar varios minutos.
        </p>
      )}

      {data.editable && (
        <div className="flex flex-wrap gap-2">
          <Button type="submit" variant="dark" isLoading={update.isPending}>
            Guardar
          </Button>
          <Button onClick={goBack} disabled={update.isPending}>
            Cancelar
          </Button>
          <Button className="sm:ml-auto" onClick={handleRestore} disabled={update.isPending}>
            Restablecer valores
          </Button>
        </div>
      )}
    </form>
  )
}
