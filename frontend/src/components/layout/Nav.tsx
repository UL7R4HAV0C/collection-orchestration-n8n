import { NavLink } from 'react-router-dom'

const links = [
  { to: '/',            label: 'Cases' },
  { to: '/approvals',   label: 'Approvals' },
  { to: '/activity',    label: 'Activity' },
  { to: '/executions',  label: 'Executions' },
]

export function Nav() {
  return (
    <nav className="w-[200px] bg-white border-r border-gray-200 shrink-0 pt-4">
      {links.map(({ to, label }) => (
        <NavLink
          key={to}
          to={to}
          end={to === '/'}
          className={({ isActive }) =>
            `block px-4 py-2.5 text-sm border-l-2 transition-colors ${
              isActive
                ? 'border-indigo-600 text-indigo-600 font-medium bg-indigo-50'
                : 'border-transparent text-gray-600 hover:text-gray-900 hover:bg-gray-50'
            }`
          }
        >
          {label}
        </NavLink>
      ))}
    </nav>
  )
}
