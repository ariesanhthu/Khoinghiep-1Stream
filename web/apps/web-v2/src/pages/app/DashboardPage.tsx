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
    <div className="group flex min-w-0 items-center gap-3 border-b border-border/70 px-1 py-5 last:border-b-0 sm:border-b-0 sm:border-r sm:px-5 sm:first:pl-0 sm:last:border-r-0">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-secondary text-primary transition-colors group-hover:bg-primary group-hover:text-white">
          <Icon className="h-5 w-5" />
        </div>
        <div className="min-w-0">
          <p className="text-sm text-muted-foreground">{label}</p>
          <p className="tabular-nums truncate text-xl font-bold tracking-tight">{value}</p>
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
      <PageHeader title="Tổng quan" description="Tình trạng tài khoản và hoạt động gần đây." />

      <section className="grid rounded-2xl border border-border/80 bg-card px-5 shadow-[0_1px_2px_hsl(var(--ink)/.04)] sm:grid-cols-2 lg:grid-cols-3">
        <StatCard
          icon={Crown}
          label="Gói hiện tại"
          value={currentPlan?.name ?? 'Chưa kích hoạt'}
        />
        <StatCard icon={Clock} label="Ngày dùng thử còn lại" value={daysLeft} />
        <StatCard
          icon={Link2}
          label="Kênh demo đã kết nối"
          value={`${connectedPlatforms.length}/4`}
        />
        <StatCard icon={BookOpen} label="Khóa học" value={products.length} />
        <StatCard icon={Mic} label="Giọng nói" value={voices.length} />
        <StatCard icon={Users} label="Người mẫu" value={models.length} />
      </section>

      {/* Quota */}
      {subscription && currentPlan && (
        <Card className="mt-6 bg-card/70">
          <CardHeader>
            <CardTitle className="text-base">Hạn mức video tháng này</CardTitle>
          </CardHeader>
          <CardContent>
            <QuotaBar
              label="Video đã dùng tháng này"
              used={subscription.videosUsed}
              total={currentPlan.maxVideosPerMonth}
            />
          </CardContent>
        </Card>
      )}

      {/* Quick start live */}
      <Card className="relative mt-6 overflow-hidden border-0 bg-ink text-white">
        <div className="pointer-events-none absolute inset-y-0 right-0 w-1/2 bg-[radial-gradient(circle_at_80%_50%,hsl(var(--primary)/.38),transparent_65%)]" />
        <div className="relative flex flex-col items-start justify-between gap-5 p-6 sm:flex-row sm:items-center lg:p-8">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-white/15 bg-white/10">
              <Radio className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-bold">Bắt đầu live nhanh</h2>
              <p className="mt-1 max-w-xl text-sm leading-6 text-slate-300">
                Chọn khóa học, giọng và người dẫn để tạo bản live tuyển sinh mẫu.
              </p>
            </div>
          </div>
          <Button
            variant="default"
            size="lg"
            className="shrink-0 bg-amber-300 text-ink hover:bg-amber-200"
            onClick={() => navigate('/live/setup')}
          >
            <Play className="h-4 w-4" /> Bắt đầu Live
          </Button>
        </div>
      </Card>

      {/* Recent videos */}
      <div className="mt-8">
        <div className="mb-4 flex items-end justify-between">
          <div><p className="eyebrow text-primary">Thư viện</p><h2 className="mt-1 text-xl font-bold tracking-tight">Video gần đây</h2></div>
          <span className="text-sm text-muted-foreground">{RECENT_VIDEOS.length} nội dung</span>
        </div>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {RECENT_VIDEOS.map((video) => (
            <Card key={video.id} className="group overflow-hidden border-0 bg-card transition-transform duration-200 hover:-translate-y-0.5">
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
