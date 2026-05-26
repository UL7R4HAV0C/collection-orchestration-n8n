import { NavLink } from 'react-router-dom'

const links = [
  { to: '/',           label: 'Cases',      dot: 'bg-indigo-400' },
  { to: '/approvals',  label: 'Approvals',  dot: 'bg-amber-400' },
  { to: '/activity',   label: 'Activity',   dot: 'bg-teal-400' },
  { to: '/executions', label: 'Executions', dot: 'bg-violet-400' },
]

export function Nav() {
  return (
    <nav className="w-[200px] shrink-0 flex flex-col select-none"
         style={{ background: '#0f172a', borderRight: '1px solid rgba(255,255,255,0.05)' }}>

      {/* Brand */}
      <div className="px-5 py-5" style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
        <div className="flex items-center gap-2.5 mb-1">
          <div className="w-7 h-7 rounded-lg bg-indigo-500 flex items-center justify-center shrink-0"
               style={{ boxShadow: '0 0 12px rgba(99,102,241,0.4)' }}>
            <span className="text-white text-xs font-black tracking-tighter">CN</span>
          </div>
          <div>
            <p className="text-xs font-semibold text-white leading-tight">Collections Team</p>
            <p className="text-[9px] text-slate-500 tracking-widest uppercase leading-tight">Collections</p>
          </div>
        </div>
      </div>

      {/* Links */}
      <div className="flex-1 pt-2 px-2">
        <p className="text-[9px] text-slate-600 tracking-widest uppercase px-2 pt-2 pb-1.5">Navigation</p>
        {links.map(({ to, label, dot }) => (
          <NavLink
            key={to}
            to={to}
            end={to === '/'}
            className={({ isActive }) =>
              `nav-item flex items-center gap-3 px-3 py-2.5 rounded-md mb-0.5 text-sm transition-all duration-150 ${
                isActive
                  ? 'bg-indigo-600 text-white font-medium'
                  : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`
            }
          >
            {({ isActive }) => (
              <>
                <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${isActive ? 'bg-white' : dot} ${isActive ? '' : 'opacity-50'}`} />
                {label}
              </>
            )}
          </NavLink>
        ))}
      </div>

      {/* Footer */}
      <div className="px-5 py-3" style={{ borderTop: '1px solid rgba(255,255,255,0.05)' }}>
        <div className="flex items-center gap-1.5">
          <span className="w-1.5 h-1.5 rounded-full bg-green-400 animate-pulse" />
          <p className="text-[10px] text-slate-600">n8n 2.20.6 · live</p>
        </div>
      </div>
    </nav>
  )
}
