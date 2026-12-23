import {
  Bank,
  ChatText,
  CheckCircle,
  Coins,
  type Icon,
  Lightning,
  LinkSimple,
  MagnifyingGlass,
  Path,
  Phone,
  XCircle,
} from '@phosphor-icons/react'
import { Link } from '@tanstack/react-router'
import type { ActivityEvent } from '../domain/case'
import { dayTime, time } from '../domain/format'

const ICONS: Record<string, Icon> = {
  sms: ChatText,
  whatsapp: ChatText,
  call: Phone,
  payment_link: LinkSimple,
  payment: Coins,
  field: Path,
  analysis: MagnifyingGlass,
  mandate: Bank,
  debit: Bank,
  bounce: Lightning,
}

export function EventList({ events, showCase = false }: { events: ActivityEvent[]; showCase?: boolean }) {
  return (
    <ol className="events">
      {events.map((item) => {
        const Mark = item.ok ? (ICONS[item.kind] ?? CheckCircle) : XCircle
        return (
          <li key={`${item.loan_id}${item.timestamp}${item.event}`} className={item.ok ? '' : 'failed'}>
            <time dateTime={item.timestamp} title={dayTime(item.timestamp)}>
              {time(item.timestamp)}
            </time>
            <Mark size={20} weight="bold" aria-hidden />
            <span>
              <span className="what">
                {!item.ok && 'Failed: '}
                {item.event}
              </span>
              {showCase && (
                <span className="sub">
                  <Link to="/cases/$loanId" params={{ loanId: item.loan_id }}>
                    {item.customer_name ?? item.loan_id}
                  </Link>
                </span>
              )}
            </span>
          </li>
        )
      })}
    </ol>
  )
}

/** Splits a newest-first list into days, keeping the order. */
export function byDay(
  events: ActivityEvent[],
  label: (value: string) => string,
): [string, ActivityEvent[]][] {
  const groups = new Map<string, ActivityEvent[]>()
  for (const item of events) {
    const key = label(item.timestamp)
    groups.set(key, [...(groups.get(key) ?? []), item])
  }
  return [...groups]
}
