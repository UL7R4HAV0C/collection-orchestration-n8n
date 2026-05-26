import { NavLink } from 'react-router-dom'

const links = [
  { to: '/',           label: 'Cases',      dot: '#6366f1' },
  { to: '/approvals',  label: 'Approvals',  dot: '#f59e0b' },
  { to: '/activity',   label: 'Activity',   dot: '#10b981' },
  { to: '/executions', label: 'Executions', dot: '#8b5cf6' },
]

export function Nav() {
  return (
    <nav className="w-[200px] shrink-0 flex flex-col bg-surface select-none border-r border-border">
      {/* Brand */}
      <div className="px-5 py-5 border-b border-border">
        <div className="flex items-center gap-2.5">
          <div
            className="w-7 h-7 rounded-lg shrink-0 flex items-center justify-center"
            style={{ background: 'linear-gradient(135deg, #6366f1, #8b5cf6)' }}
          >
            <span className="text-white text-[10px] font-black tracking-tighter">CN</span>
          </div>
          <div>
            <p className="text-[12px] font-semibold text-foreground leading-tight">Collections Team</p>
            <p className="text-[9px] text-muted tracking-[0.12em] uppercase">Collections</p>
          </div>
        </div>
      </div>

      {/* Links */}
      <div className="flex-1 px-3 pt-3">
        <p className="text-[9px] text-muted tracking-[0.15em] uppercase px-2 pb-2">Navigation</p>
        {links.map(({ to, label, dot }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `nav-item flex items-center gap-2.5 px-3 py-2 rounded-lg mb-0.5 text-[13px] font-medium ${
                isActive
                  ? 'bg-accent-soft text-accent'
                  : 'text-muted hover:text-foreground hover:bg-default'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <span
                  className="w-1.5 h-1.5 rounded-full shrink-0"
                  style={{
                    background: isActive ? dot : 'var(--border)',
                    boxShadow: isActive ? `0 0 5px ${dot}90` : 'none',
                  }}
                />
                {label}
              </>
            )}
          </NavLink>
        ))}
      </div>

      {/* Footer */}
      <div className="px-5 py-3.5 border-t border-border">
        <div className="flex items-center gap-1.5">
          <span className="relative flex h-1.5 w-1.5">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-60" />
            <span className="relative inline-flex rounded-full h-1.5 w-1.5 bg-green-500" />
          </span>
          <p className="text-[10px] text-muted">n8n 2.20.6 · live</p>
        </div>
      </div>
    </nav>
  )
}
