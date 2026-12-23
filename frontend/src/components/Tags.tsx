import { WarningDiamond } from '@phosphor-icons/react'
import type { CaseStatus, RiskPriority } from '../domain/case'
import { needsPerson, STATUS_LABEL } from '../domain/journey'

export function StatusTag({ status, onHold = false }: { status: CaseStatus; onHold?: boolean }) {
  const tone = needsPerson(status) ? 'calls' : status === 'CLOSED' ? 'done' : ''
  return <span className={`tag ${tone}`}>{onHold ? 'Visit on hold' : STATUS_LABEL[status]}</span>
}

export function HighPriority({ risk }: { risk: RiskPriority }) {
  if (risk !== 'HIGH') return null
  return (
    <span className="high">
      <WarningDiamond size={18} weight="fill" aria-hidden /> High priority
    </span>
  )
}
