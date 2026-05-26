import { TopBar } from './TopBar'
import { Nav } from './Nav'

interface Props {
  children: React.ReactNode
  lastUpdated?: Date | null
  hideNav?: boolean
}

export function Shell({ children, lastUpdated = null, hideNav = false }: Props) {
  return (
    <div className="h-screen flex flex-col bg-gray-50">
      <TopBar lastUpdated={lastUpdated} />
      <div className="flex flex-1 overflow-hidden">
        {!hideNav && <Nav />}
        <main className="flex-1 overflow-y-auto p-6">{children}</main>
      </div>
    </div>
  )
}
