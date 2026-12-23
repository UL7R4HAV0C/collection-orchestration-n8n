import type { ReactNode } from 'react'
import { usePageTitle } from './usePageTitle'

/** The green band every page opens with. It stays in place while the page loads or fails. */
export function PageHead({ title, text, children }: { title: string; text?: string; children?: ReactNode }) {
  usePageTitle(title)
  return (
    <div className="band on-dark">
      <header className="page-head">
        <h1>{title}</h1>
        {text && <p>{text}</p>}
      </header>
      {children}
    </div>
  )
}
