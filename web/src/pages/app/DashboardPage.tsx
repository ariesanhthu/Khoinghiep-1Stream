import { useNavigate } from 'react-router-dom'
import {
  Crown,
  Clock,
  Link2,
  BookOpen,
  Mic,
  Users,
  Radio,
  Play,
  ArrowUpRight,
  WandSparkles,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { QuotaBar } from '@/components/common/QuotaBar'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
} from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'
import { useSubscriptionStore } from '@/store/subscriptionStore'
import { useProductStore } from '@/store/productStore'
import { useVoiceStore } from '@/store/voiceStore'
import { useModelStore } from '@/store/modelStore'
import { usePlatformStore } from '@/store/platformStore'

interface RecentVideo {
  id: string
  title: string
  status: string
  image: string
}

const RECENT_VIDEOS: RecentVideo[] = [
  { id: 'recent1', title: 'Live tuyển sinh — IELTS Foundation 5.5', status: 'Đã duyệt', image: '/images/education/teacher-laptop.webp' },
  { id: 'recent2', title: 'Hỏi đáp đầu vào — TOPIK I', status: 'Hoàn tất', image: '/images/education/language-classroom.webp' },
  { id: 'recent3', title: 'Mời đăng ký học thử giao tiếp', status: 'Đã duyệt', image: '/images/education/teacher-laptop.webp' },
  { id: 'recent4', title: 'Nhắc lịch khai giảng tháng 8', status: 'Bản nháp', image: '/images/education/language-classroom.webp' },
]

function StatCard({
  icon: Icon,
  label,
  value,
}: {
  icon: LucideIcon
  label: string
  value: string | number
}) {
  return (
    <div className="group flex min-w-0 items-center gap-3 py-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[11px] bg-secondary/80 text-primary transition-all duration-200 group-hover:-translate-y-0.5 group-hover:bg-primary group-hover:text-white">
          <Icon className="h-5 w-5" />
        </div>
        <div className="min-w-0">
          <p className="text-[11px] font-semibold text-muted-foreground">{label}</p>
          <p className="tabular-nums truncate text-lg font-extrabold tracking-[-.03em]">{value}</p>
        </div>
    </div>
  )
}

export function DashboardPage() {
  const navigate = useNavigate()

  const subscription = useSubscriptionStore((s) => s.subscription)
  const currentPlan = useSubscriptionStore((s) => s.currentPlan())
  const daysLeft = useSubscriptionStore((s) => s.trialDaysLeft())

  const products = useProductStore((s) => s.products)
  const voices = useVoiceStore((s) => s.voices)
  const models = useModelStore((s) => s.models)
  const platforms = usePlatformStore((s) => s.platforms)
  const connectedPlatforms = platforms.filter((p) => p.connected)

  return (
    <div>
      <PageHeader title="Chào buổi sáng" description="Mọi thứ đã sẵn sàng cho phiên livestream tiếp theo của bạn." />

      <section className="grid gap-5 lg:grid-cols-[1.45fr_.75fr]">
        <Card className="relative min-h-[320px] overflow-hidden border-0 bg-[#0b1729] text-white">
          <div className="pointer-events-none absolute -right-12 -top-24 h-80 w-80 rounded-full bg-primary/40 blur-3xl" />
          <div className="pointer-events-none absolute bottom-0 right-0 h-full w-2/5 opacity-20 [background-image:radial-gradient(circle,white_1px,transparent_1px)] [background-size:18px_18px]" />
          <div className="relative flex h-full flex-col justify-between p-7 sm:p-9">
            <div>
              <div className="mb-8 inline-flex items-center gap-2 border-l-2 border-amber-300 pl-3 text-xs font-bold tracking-wide text-amber-200"><WandSparkles className="h-4 w-4" /> AI LIVE STUDIO</div>
              <h2 className="max-w-xl text-3xl font-extrabold leading-[1.08] tracking-[-.045em] sm:text-4xl">Biến nội dung khóa học thành một phiên live có thể duyệt.</h2>
              <p className="mt-4 max-w-lg text-sm leading-6 text-slate-300">Chọn tài liệu, giọng và người dẫn. 1Stream sẽ dựng bản xem trước để đội ngũ cùng kiểm tra trước khi phát.</p>
            </div>
            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Button size="lg" className="bg-amber-300 text-ink hover:bg-amber-200" onClick={() => navigate('/live/setup')}><Play className="h-4 w-4" /> Tạo phiên live</Button>
              <button type="button" onClick={() => navigate('/live/preview')} className="group inline-flex items-center gap-2 text-sm font-semibold text-slate-300 transition hover:text-white">Mở bản xem trước <ArrowUpRight className="h-4 w-4 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" /></button>
            </div>
          </div>
        </Card>

        <Card className="bg-card/90 p-6 sm:p-7">
          <div className="flex items-start justify-between"><div><p className="eyebrow text-primary">Trạng thái</p><h2 className="mt-2 text-xl font-extrabold tracking-tight">Workspace hôm nay</h2></div><span className="rounded-md bg-emerald-50 px-2 py-1 text-[10px] font-bold text-emerald-700">Sẵn sàng</span></div>
          <div className="mt-5 grid grid-cols-2 gap-x-5 gap-y-2">
            <StatCard icon={Crown} label="Gói hiện tại" value={currentPlan?.name ?? 'Chưa kích hoạt'} />
            <StatCard icon={Clock} label="Ngày dùng thử" value={daysLeft} />
            <StatCard icon={Link2} label="Kênh kết nối" value={`${connectedPlatforms.length}/4`} />
            <StatCard icon={BookOpen} label="Khóa học" value={products.length} />
            <StatCard icon={Mic} label="Giọng nói" value={voices.length} />
            <StatCard icon={Users} label="Người mẫu" value={models.length} />
          </div>
          {subscription && currentPlan && <div className="mt-5 border-t border-border/70 pt-5"><QuotaBar label="Video đã dùng tháng này" used={subscription.videosUsed} total={currentPlan.maxVideosPerMonth} /></div>}
        </Card>
      </section>

      {/* Recent videos */}
      <div className="mt-10">
        <div className="mb-4 flex items-end justify-between">
          <div><p className="eyebrow text-primary">Thư viện</p><h2 className="mt-1 text-xl font-bold tracking-tight">Video gần đây</h2></div>
          <span className="text-sm text-muted-foreground">{RECENT_VIDEOS.length} nội dung</span>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-[1.25fr_1fr_1fr]">
          {RECENT_VIDEOS.map((video) => (
            <Card key={video.id} className="group overflow-hidden border-0 bg-card transition-all duration-200 hover:-translate-y-1 hover:shadow-[0_24px_48px_-30px_hsl(var(--ink)/.4)] first:sm:col-span-2 first:lg:col-span-1 first:lg:row-span-2">
              <div className="relative aspect-video">
                <img
                  src={video.image}
                  alt={video.title}
                  className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.025]"
                />
                <Badge variant="success" className="absolute right-2 top-2">
                  {video.status}
                </Badge>
              </div>
              <CardContent className="p-4">
                <p className="line-clamp-2 text-sm font-medium">{video.title}</p>
                <CardDescription className="mt-1">1STREAM AI</CardDescription>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </div>
  )
}
