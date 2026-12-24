import { LockSimple } from '@phosphor-icons/react'
import type { CaseAction } from '../api/queries'
import { whoCan } from '../domain/roles'

/** Stands where the buttons would be when the signed-in person may not use them. */
export function RoleNote({ action }: { action: CaseAction }) {
  return (
    <p className="note">
      <LockSimple size={22} weight="fill" aria-hidden />
      <span>This step needs {whoCan(action)}. Your account can only look at it.</span>
    </p>
  )
}
