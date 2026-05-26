import { Link } from 'react-router-dom'
import { Chip } from '@heroui/react'
import { buttonVariants } from '@heroui/styles'
import { Shell } from '../components/layout/Shell'
import { useCases } from '../hooks/useCases'

export function Approvals() {
  const { data: cases, lastUpdated } = useCases()
  const fieldPending = (cases ?? []).filter(c => c.case_status === 'FIELD_PENDING')
  const rehabAllocated = (cases ?? []).filter(c => c.case_status === 'REHAB_ALLOCATED')

  function Section({ title, items, actionLabel, actionHref, accentColor }: {
    title: string
    items: typeof fieldPending
    actionLabel: string
    actionHref: (id: string) => string
    accentColor: string
  }) {
    return (
      <div className="bg-surface rounded-xl border border-border overflow-hidden fade-up" style={{ boxShadow: 'var(--shadow-surface)' }}>
        <div className="px-5 py-4 border-b border-border flex items-center justify-between bg-background">
          <div className="flex items-center gap-2.5">
            <div className="w-2.5 h-2.5 rounded-full" style={{ background: accentColor }} />
            <h2 className="text-sm font-semibold text-foreground">{title}</h2>
          </div>
          <Chip size="sm" variant="soft" color="default">{items.length} pending</Chip>
        </div>
        {items.length === 0 ? (
          <p className="px-5 py-8 text-sm text-muted">All clear — no pending items</p>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-border">
                {['Loan ID', 'Customer', 'EMI', ''].map(h => (
                  <th key={h} className="px-5 py-3 text-left text-[10px] font-semibold text-muted uppercase tracking-widest">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((c, i) => (
                <tr key={c.loan_id} className="tr-hover border-b border-border hover:bg-background fade-up" style={{ animationDelay: `${i * 30}ms` }}>
                  <td className="px-5 py-3.5 text-sm font-mono font-semibold text-accent">{c.loan_id}</td>
                  <td className="px-5 py-3.5 text-sm text-foreground">{c.customer_name}</td>
                  <td className="px-5 py-3.5 text-sm text-foreground">₹{Number(c.emi_amount).toLocaleString('en-IN')}</td>
                  <td className="px-5 py-3.5 text-right">
                    <Link
                      to={actionHref(c.loan_id)}
                      className={buttonVariants({ variant: 'secondary', size: 'sm' })}
                    >
                      {actionLabel} →
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    )
  }

  return (
    <Shell lastUpdated={lastUpdated}>
      <div className="space-y-5">
        <Section
          title="Awaiting Field Approval"
          items={fieldPending}
          actionLabel="Review"
          actionHref={id => `/cases/${id}/approve`}
          accentColor="#6366f1"
        />
        <Section
          title="Awaiting E-Mandate"
          items={rehabAllocated}
          actionLabel="Tele Dashboard"
          actionHref={id => `/cases/${id}/tele`}
          accentColor="#8b5cf6"
        />
      </div>
    </Shell>
  )
}
