import { TopBar } from './TopBar'
import { Nav } from './Nav'

interface Props {
  children: React.ReactNode
  lastUpdated?: Date | null
  hideNav?: boolean
}

export function Shell({ children, lastUpdated = null, hideNav = false }: Props) {
  return (
    <div className="h-screen flex overflow-hidden" style={{ background: '#0f172a' }}>
      {!hideNav && <Nav />}
      <div className="flex-1 flex flex-col overflow-hidden" style={{ background: '#f8fafc' }}>
        {!hideNav && <TopBar lastUpdated={lastUpdated} />}
        <main className="flex-1 overflow-y-auto content-area p-6">
          {children}
        </main>
      </div>
    </div>
  )
}
