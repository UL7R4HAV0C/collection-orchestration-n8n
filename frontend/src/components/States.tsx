import { ArrowClockwise, WarningCircle } from '@phosphor-icons/react'
import type { ReactNode } from 'react'

export function Loading({ label, heights }: { label: string; heights: number[] }) {
  return (
    <div className="stack" role="status">
      <span className="sr-only">{label}</span>
      {heights.map((height, index) => (
        <div key={index} className="skeleton" style={{ height }} />
      ))}
    </div>
  )
}

export function LoadError({ error, retry }: { error: Error; retry: () => void }) {
  return (
    <div className="panel empty" role="alert">
      <h2>This page could not load</h2>
      <p>{error.message}</p>
      <button type="button" className="button" onClick={retry}>
        <ArrowClockwise size={20} weight="bold" aria-hidden /> Try again
      </button>
    </div>
  )
}

export function ErrorNote({ error }: { error: Error | null }) {
  if (!error) return null
  return (
    <p className="note bad" role="alert">
      <WarningCircle size={22} weight="fill" aria-hidden />
      <span>{error.message}</span>
    </p>
  )
}

/** Shown above data that is still on screen but could not be refreshed. */
export function Stale({ error }: { error: Error | null }) {
  if (!error) return null
  return (
    <p className="note bad stale-note" role="alert">
      <WarningCircle size={22} weight="fill" aria-hidden />
      <span>Not updating, so this may be out of date. {error.message}</span>
    </p>
  )
}

/** A form problem, linked to its field with aria-describedby. */
export function Problem({ id, children }: { id: string; children: string | null | false }) {
  return (
    <span id={id} className="problem" role="alert">
      {children}
    </span>
  )
}

export function Empty({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="empty">
      <h3>{title}</h3>
      {children}
    </div>
  )
}
