import type { LucideIcon } from 'lucide-react'
import { formatVND } from '@/lib/utils'
import type { Campaign } from './live-campaigns.data'

export type Sentiment = 'hot' | 'warm' | 'neutral'
export type CameraFilter = 'none' | 'retro' | 'cool' | 'glow' | 'bw'

export interface ChatItem {
  id: number
  name: string
  text: string
  intent: string
  answer: string
  sentiment: Sentiment
}

export type AssetType = 'image' | 'video'

export interface ContentAsset {
  id: number
  title: string
  duration: string
  icon: LucideIcon
  active?: boolean
  muted?: boolean
  bars?: boolean
  isCreating?: boolean
  thumbnail?: string
  videoSrc?: string
  type: AssetType
  productLabel: string
  tier?: 'goc' | 'free' | 'pro'
  gradientFrom?: string
  gradientTo?: string
}

export const SHOPPERS = [
  'Hoàng Nam', 'Minh Thư', 'Lê Tuyết', 'Bảo Anh',
  'Thanh Vy', 'Gia Hân', 'Quốc Bảo', 'Mai Linh',
]

export const FILTER_LABELS: { value: CameraFilter; label: string }[] = [
  { value: 'none', label: 'Bình thường' },
  { value: 'retro', label: 'Retro Gold' },
  { value: 'cool', label: 'Cool Tech' },
  { value: 'glow', label: 'Beauty Glow' },
  { value: 'bw', label: 'Drama B&W' },
]

export const COPILOT_COMMANDS = [
  { label: '📣 Mời đăng ký học thử', prompt: 'Mời người xem để lại từ khóa HỌC THỬ để nhận biểu mẫu đăng ký và lịch tư vấn phù hợp.' },
  { label: '🗓️ Nhắc lịch khai giảng', prompt: 'Thông báo ngày khai giảng và lịch học đã được duyệt của chiến dịch hiện tại.' },
  { label: '🎓 Giới thiệu lộ trình', prompt: 'Tóm tắt lộ trình, đối tượng phù hợp và mục tiêu đầu ra của khóa học hiện tại.' },
  { label: '💬 Đọc bình luận mới nhất', prompt: 'Đọc bình luận mới nhất và trả lời trong phạm vi dữ liệu tuyển sinh đã được trung tâm duyệt.' },
]

function normalizeVietnamese(text: string) {
  return text
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

const PRICE_PATTERN = /\b(hoc phi|le phi|gia|xin gia|bao gia|gia khoa|gia ca|gia bao nhieu|bao nhieu tien|dong phi)\b/
const PROMOTION_PATTERN = /\b(giam gia|uu dai|khuyen mai|ma giam|voucher)\b/
const SCHEDULE_PATTERN = /\b(khai giang|lich|lich hoc|xin lich|lich khai giang|lich lop|gio hoc|khung gio|ca hoc|cuoi tuan|thu may)\b/
const FORMAT_PATTERN = /\b(online|offline|truc tuyen|truc tiep|tai trung tam|hoc o dau)\b/
const COURSE_PATTERN = /\b(mat goc|chua biet|nguoi moi|dau vao|trinh do|lo trinh|dau ra|topik|phu hop)\b/
const LEAD_PATTERN = /\b(hoc thu|kiem tra|dang ky|tu van|lien he|giu cho)\b/

export function detectIntent(text: string) {
  const normalized = normalizeVietnamese(text)
  if (PRICE_PATTERN.test(normalized) || PROMOTION_PATTERN.test(normalized)) return 'Học phí & ưu đãi'
  if (SCHEDULE_PATTERN.test(normalized) || FORMAT_PATTERN.test(normalized)) return 'Lịch & hình thức học'
  if (COURSE_PATTERN.test(normalized)) return 'Tư vấn khóa học'
  if (LEAD_PATTERN.test(normalized)) return 'Lead tuyển sinh'
  return 'Tương tác'
}

export function buildAnswer(text: string, campaign: Campaign) {
  const { product, schedule, learningFormat } = campaign
  const normalized = normalizeVietnamese(text)
  if (PRICE_PATTERN.test(normalized)) {
    return `Học phí ${product.name} là ${formatVND(product.price)}. Chính sách ưu đãi sẽ áp dụng theo thời hạn trung tâm công bố.`
  }
  if (PROMOTION_PATTERN.test(normalized)) {
    return `Trung tâm đang có ưu đãi đăng ký sớm cho ${product.name}. Tư vấn viên sẽ xác nhận mức áp dụng trước khi bạn đóng học phí.`
  }
  if (SCHEDULE_PATTERN.test(normalized)) {
    return `Lớp khai giảng ngày ${schedule.startDate}, học ${schedule.classTime}. ${learningFormat}.`
  }
  if (FORMAT_PATTERN.test(normalized)) {
    return `${learningFormat}. Tư vấn viên sẽ giúp bạn chọn lớp phù hợp với lịch cá nhân.`
  }
  if (COURSE_PATTERN.test(normalized)) {
    return `${product.description} ${campaign.outcome}`
  }
  if (LEAD_PATTERN.test(normalized)) {
    return `Bạn có thể để lại từ khóa HỌC THỬ để nhận biểu mẫu đăng ký ${product.name}. 1Stream chỉ ghi nhận thông tin liên hệ khi bạn đồng ý.`
  }
  return `Cảm ơn bạn đã quan tâm ${product.name}. Nếu câu hỏi nằm ngoài dữ liệu đã duyệt, tư vấn viên của trung tâm sẽ hỗ trợ thêm.`
}

export function toChatItem(text: string, index: number, campaign: Campaign): ChatItem {
  const intent = detectIntent(text)
  const normalized = normalizeVietnamese(text)
  const hasBuyingSignal = PRICE_PATTERN.test(normalized) || LEAD_PATTERN.test(normalized)
  return {
    id: index,
    name: SHOPPERS[index % SHOPPERS.length],
    text,
    intent,
    answer: buildAnswer(text, campaign),
    sentiment: hasBuyingSignal ? 'hot' : intent === 'Tương tác' ? 'neutral' : 'warm',
  }
}

export function getFilterClass(filter: CameraFilter) {
  switch (filter) {
    case 'retro': return 'sepia-[0.4] saturate-[1.3] contrast-[0.95] brightness-[1.02]'
    case 'cool': return 'contrast-[1.12] brightness-[1.04] saturate-[1.08] hue-rotate-[8deg]'
    case 'glow': return 'brightness-[1.12] saturate-[1.1] contrast-[1.05] blur-[0.15px]'
    case 'bw': return 'grayscale-[1] contrast-[1.25] brightness-[0.98]'
    default: return ''
  }
}
