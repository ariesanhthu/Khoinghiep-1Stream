import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { Topbar } from './Topbar'

export function AppLayout() {
  const [navigationOpen, setNavigationOpen] = useState(false)

  return (
    <div className="workspace-surface flex min-h-[100dvh] overflow-hidden">
      <a href="#main-content" className="fixed left-4 top-3 z-[100] -translate-y-20 rounded-lg bg-ink px-4 py-2 text-sm font-semibold text-white transition focus:translate-y-0">
        Bỏ qua điều hướng
      </a>
      <Sidebar open={navigationOpen} onClose={() => setNavigationOpen(false)} />
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <Topbar onOpenNavigation={() => setNavigationOpen(true)} />
        <main id="main-content" className="flex-1 overflow-y-auto px-4 pb-12 pt-6 sm:px-7 lg:px-10 lg:pb-16 lg:pt-9">
          <div className="page-shell"><Outlet /></div>
        </main>
      </div>
    </div>
  )
}
