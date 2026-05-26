import { Link } from 'react-router-dom'
import { Shell } from '../components/layout/Shell'
import { useCases } from '../hooks/useCases'

export function Approvals() {
  const { data: cases, lastUpdated } = useCases()

  const fieldPending = (cases ?? []).filter(c => c.case_status === 'FIELD_PENDING')
  const rehabAllocated = (cases ?? []).filter(c => c.case_status === 'REHAB_ALLOCATED')

  function Section({ title, items, actionLabel, actionHref }: {
    title: string
    items: typeof fieldPending
    actionLabel: string
    actionHref: (id: string) => string
  }) {
    return (
      <div className="bg-white border border-gray-200 rounded-lg">
        <div className="px-5 py-4 border-b border-gray-100 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-gray-900">{title}</h2>
          <span className="text-xs text-gray-400">{items.length} pending</span>
        </div>
        {items.length === 0 ? (
          <p className="px-5 py-6 text-sm text-gray-400">No pending items</p>
        ) : (
          <table className="w-full">
            <thead>
              <tr className="border-b border-gray-100">
                {['Loan ID', 'Customer', 'EMI', 'Agent', ''].map(h => (
                  <th key={h} className="px-5 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wide">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map(c => (
                <tr key={c.loan_id} className="border-b border-gray-50 hover:bg-gray-50">
                  <td className="px-5 py-3 text-sm font-mono text-indigo-600">{c.loan_id}</td>
                  <td className="px-5 py-3 text-sm text-gray-900">{c.customer_name}</td>
                  <td className="px-5 py-3 text-sm text-gray-600">₹{Number(c.emi_amount).toLocaleString('en-IN')}</td>
                  <td className="px-5 py-3 text-sm text-gray-600">—</td>
                  <td className="px-5 py-3 text-right">
                    <Link to={actionHref(c.loan_id)} className="text-xs font-medium text-indigo-600 hover:text-indigo-800">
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
      <h1 className="text-base font-semibold text-gray-900 mb-6">Pending Actions</h1>
      <div className="space-y-6">
        <Section title="Awaiting Field Approval" items={fieldPending} actionLabel="Review" actionHref={id => `/cases/${id}/approve`} />
        <Section title="Awaiting E-Mandate" items={rehabAllocated} actionLabel="Tele Dashboard" actionHref={id => `/cases/${id}/tele`} />
      </div>
    </Shell>
  )
}
