import { useId, useState, type ReactNode } from 'react'

const control =
  'w-full rounded-lg bg-white px-3 py-2 text-sm ring-1 ring-slate-300 focus-visible:outline-2 focus-visible:outline-slate-900'

type FieldProps = { label: string; hint?: ReactNode }

const Field = ({ id, label, hint, children }: FieldProps & { id: string; children: ReactNode }) => (
  <div className="flex flex-col gap-1">
    <label htmlFor={id} className="text-sm font-medium text-slate-700">
      {label}
    </label>
    {children}
    {hint && (
      <p id={`${id}-hint`} className="text-xs text-slate-500">
        {hint}
      </p>
    )}
  </div>
)

export type Option = { value: string; label: string }

type SelectFieldProps = FieldProps & {
  value: string
  options: Option[]
  onChange: (value: string) => void
}

export const SelectField = ({ label, hint, value, options, onChange }: SelectFieldProps) => {
  const id = useId()
  // Un valor que no está en la lista (del .env o un dispositivo desconectado) no debe perderse.
  const known = options.some((option) => option.value === value)
  return (
    <Field id={id} label={label} hint={hint}>
      <select
        id={id}
        aria-describedby={hint ? `${id}-hint` : undefined}
        className={control}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      >
        {!known && <option value={value}>{value}</option>}
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </Field>
  )
}

type NumberFieldProps = FieldProps & {
  value: number | null
  min: number
  max: number
  step: number
  /** Texto que se muestra vacío. Si se indica, el campo es opcional y vacío equivale a null. */
  placeholder?: string
  onChange: (value: number | null) => void
}

export const NumberField = ({ label, hint, value, placeholder, onChange, ...limits }: NumberFieldProps) => {
  const id = useId()
  // Se guarda lo escrito tal cual: "0." a medio escribir no es un número, pero no debe borrarse.
  const [text, setText] = useState(value === null ? '' : String(value))
  return (
    <Field id={id} label={label} hint={hint}>
      <input
        id={id}
        type="number"
        aria-describedby={hint ? `${id}-hint` : undefined}
        className={control}
        value={text}
        placeholder={placeholder}
        required={placeholder === undefined}
        onChange={(event) => {
          setText(event.target.value)
          onChange(event.target.value === '' ? null : event.target.valueAsNumber)
        }}
        {...limits}
      />
    </Field>
  )
}

type TextAreaFieldProps = FieldProps & {
  value: string
  maxLength: number
  placeholder?: string
  onChange: (value: string) => void
}

export const TextAreaField = ({ label, hint, onChange, ...props }: TextAreaFieldProps) => {
  const id = useId()
  return (
    <Field id={id} label={label} hint={hint}>
      <textarea
        id={id}
        rows={2}
        aria-describedby={hint ? `${id}-hint` : undefined}
        className={control}
        onChange={(event) => onChange(event.target.value)}
        {...props}
      />
    </Field>
  )
}

type CheckboxFieldProps = FieldProps & { checked: boolean; onChange: (checked: boolean) => void }

export const CheckboxField = ({ label, hint, checked, onChange }: CheckboxFieldProps) => {
  const id = useId()
  return (
    <div className="flex items-start gap-3">
      <input
        id={id}
        type="checkbox"
        aria-describedby={hint ? `${id}-hint` : undefined}
        className="mt-0.5 size-4 accent-slate-900"
        checked={checked}
        onChange={(event) => onChange(event.target.checked)}
      />
      <div>
        <label htmlFor={id} className="text-sm font-medium text-slate-700">
          {label}
        </label>
        {hint && (
          <p id={`${id}-hint`} className="text-xs text-slate-500">
            {hint}
          </p>
        )}
      </div>
    </div>
  )
}
