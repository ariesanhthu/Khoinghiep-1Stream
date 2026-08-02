import { useSubscriptionStore } from '@/store/subscriptionStore'
import { Badge } from '@/components/ui/badge'
import { Link, useLocation } from 'react-router-dom'
import { Menu, Radio } from 'lucide-react'

export function Topbar({ onOpenNavigation }: { onOpenNavigation?: () => void }) {
  const { pathname } = useLocation()
  const currentPlan = useSubscriptionStore((s) => s.currentPlan())
  const daysLeft = useSubscriptionStore((s) => s.trialDaysLeft())

  const section = pathname.startsWith('/live') ? 'Live studio' : 'Workspace'

  return (
    <header className="sticky top-0 z-30 flex h-[72px] items-center gap-3 border-b border-border/60 bg-background/80 px-4 backdrop-blur-xl sm:px-7 lg:px-10">
      <button type="button" onClick={onOpenNavigation} className="grid h-10 w-10 place-items-center rounded-xl border border-border bg-card text-foreground lg:hidden" aria-label="Mở điều hướng">
        <Menu className="h-5 w-5" />
      </button>
      <div className="hidden min-w-0 items-center gap-2 text-sm font-semibold text-muted-foreground sm:flex">
        <span className="relative flex h-2 w-2"><span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-50" /><span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" /></span>
        <span>{section}</span><span className="font-normal text-border">/</span><span className="font-normal">1Stream education</span>
      </div>
      <div className="ml-auto flex items-center gap-2">
      {currentPlan ? (
        <>
          <Badge variant="warning" className="tabular-nums">Dùng thử · còn {daysLeft} ngày</Badge>
          <Link to="/subscription">
            <Badge variant="brand">Gói {currentPlan.name}</Badge>
          </Link>
        </>
      ) : (
        <Link to="/subscription">
          <Badge variant="outline">Chưa kích hoạt · Dùng thử 7 ngày</Badge>
        </Link>
      )}
      </div>
    </header>
  )
}
