import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard,
  CreditCard,
  BookOpen,
  Mic,
  Users,
  Share2,
  Radio,
  LogOut,
  X,
  CircleUserRound,
  RadioTower,
} from 'lucide-react'
import { cn } from '@/lib/utils'
import { useAuthStore } from '@/store/authStore'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'

const NAV = [
  { to: '/live/preview', label: 'Livestream Preview', icon: Radio },
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/subscription', label: 'Gói dịch vụ', icon: CreditCard },
  { to: '/products', label: 'Khóa học', icon: BookOpen },
  { to: '/voices', label: 'Giọng nói', icon: Mic },
  { to: '/models', label: 'Người mẫu', icon: Users },
  { to: '/platforms', label: 'Nền tảng', icon: Share2 },
  { to: '/facebook/channels', label: 'Facebook Page', icon: CircleUserRound },
  { to: '/facebook/multistream', label: 'Facebook Multistream', icon: RadioTower },
]

interface SidebarProps {
  open?: boolean
  onClose?: () => void
}

export function Sidebar({ open = false, onClose }: SidebarProps) {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()

  return (
    <>
      {open && <button type="button" className="fixed inset-0 z-40 bg-ink/45 backdrop-blur-sm lg:hidden" onClick={onClose} aria-label="Đóng điều hướng" />}
      <aside className={cn(
        'fixed inset-y-0 left-0 z-50 flex h-[100dvh] w-[280px] flex-col border-r border-white/10 bg-[#0b1729] text-white shadow-2xl shadow-slate-950/20 transition-transform duration-200 lg:static lg:z-auto lg:w-[268px] lg:translate-x-0',
        open ? 'translate-x-0' : '-translate-x-full'
      )}>
      <div className="flex h-[72px] items-center gap-3 border-b border-white/10 px-5">
        <img src="/images/1stream-mark.png" alt="" className="h-9 w-9 rounded-[10px] bg-white object-cover" />
        <div className="min-w-0 flex-1">
          <span className="block text-[15px] font-extrabold tracking-[.08em]">1STREAM</span>
          <span className="block text-[9px] font-semibold uppercase tracking-[.18em] text-amber-300">Education studio</span>
        </div>
        <button type="button" onClick={onClose} className="grid h-10 w-10 place-items-center rounded-xl text-slate-300 hover:bg-white/10 hover:text-white lg:hidden" aria-label="Đóng menu">
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-5" aria-label="Điều hướng ứng dụng">
        <p className="px-3 pb-2 pt-3 text-[10px] font-bold uppercase tracking-[.16em] text-slate-500">Vận hành</p>
        {NAV.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              cn(
                'group relative flex items-center gap-3 rounded-[10px] px-3 py-2.5 text-sm font-medium transition-all duration-200',
                isActive ? 'bg-white text-ink shadow-[0_8px_22px_-12px_rgba(0,0,0,.8)] before:absolute before:-left-3 before:h-5 before:w-1 before:rounded-r-full before:bg-amber-300' : 'text-slate-300 hover:translate-x-0.5 hover:bg-white/[.07] hover:text-white'
              )
            }
            onClick={onClose}
          >
            <Icon className="h-4 w-4 opacity-80 group-hover:opacity-100" />
            {label}
          </NavLink>
        ))}

        <div className="pt-3">
          <NavLink
            to="/live/setup"
            className={({ isActive }) =>
              cn(
                'flex items-center gap-3 rounded-[10px] border px-3 py-2.5 text-sm font-semibold transition-colors',
                isActive ? 'border-amber-300 bg-amber-300 text-ink' : 'border-amber-300/30 text-amber-200 hover:bg-amber-300/10'
              )
            }
            onClick={onClose}
          >
            <Radio className="h-4 w-4" />
            Thiết lập Live
          </NavLink>
        </div>
      </nav>

      <div className="border-t border-white/10 p-3">
        <div className="flex items-center gap-3 rounded-lg px-2 py-2">
          <Avatar className="h-9 w-9">
            <AvatarFallback>{(user?.name?.[0] ?? 'U').toUpperCase()}</AvatarFallback>
          </Avatar>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium truncate">{user?.name ?? 'Người dùng'}</p>
            <p className="truncate text-xs text-slate-400">{user?.email}</p>
          </div>
          <button
            onClick={() => {
              logout()
              navigate('/login')
            }}
            className="grid h-9 w-9 place-items-center rounded-lg text-slate-400 hover:bg-white/10 hover:text-white"
            title="Đăng xuất"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
      </aside>
    </>
  )
}
