import type { ReactNode } from 'react'

/** Label and value pairs. Pairs without a value are left out. */
export function Facts({ items }: { items: [label: string, value: ReactNode][] }) {
  const known = items.filter(([, value]) => value != null && value !== '' && value !== false)
  if (!known.length) return null
  return (
    <dl className="facts">
      {known.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}
