import { CaretDown, Check } from '@phosphor-icons/react'
import { Select as Radix } from 'radix-ui'

export interface Option {
  value: string
  label: string
}

export function Select({
  id,
  label,
  value,
  placeholder,
  invalid,
  describedBy,
  options,
  onChange,
}: {
  id?: string
  label?: string
  value: string
  placeholder?: string
  invalid?: boolean
  describedBy?: string
  options: Option[]
  onChange: (value: string) => void
}) {
  return (
    <Radix.Root value={value} onValueChange={onChange}>
      <Radix.Trigger
        id={id}
        aria-label={label}
        aria-invalid={invalid}
        aria-describedby={describedBy}
        className="input select"
      >
        <Radix.Value placeholder={placeholder} />
        <Radix.Icon>
          <CaretDown size={16} weight="bold" />
        </Radix.Icon>
      </Radix.Trigger>
      <Radix.Portal>
        <Radix.Content position="popper" sideOffset={4} className="select-list">
          <Radix.Viewport>
            {options.map((option) => (
              <Radix.Item key={option.value} value={option.value} className="select-item">
                <Radix.ItemText>{option.label}</Radix.ItemText>
                <Radix.ItemIndicator>
                  <Check size={16} weight="bold" />
                </Radix.ItemIndicator>
              </Radix.Item>
            ))}
          </Radix.Viewport>
        </Radix.Content>
      </Radix.Portal>
    </Radix.Root>
  )
}
