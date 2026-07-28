import { BarChart3, Clapperboard, ImageIcon, ShoppingBag, Tag } from 'lucide-react'
import type { Product } from '@/types'
import type { ContentAsset } from './live-preview.lib'

export interface CampaignSchedule {
  startDate: string
  classTime: string
}

export interface Campaign {
  id: string
  name: string
  subtitle: string
  product: Product
  assets: ContentAsset[]
  comments: string[]
  manualQuestions: string[]
  tickerText: string
  schedule: CampaignSchedule
  learningFormat: string
  outcome: string
  approvedDataStatus: string
  previewThumbnail: string
  previewModelName: string
}

const createdAt = '2026-07-01T00:00:00.000Z'

export const LIVE_CAMPAIGNS: Campaign[] = [
  {
    id: 'ielts-july-2026',
    name: 'Tuyển sinh IELTS tháng 7',
    subtitle: 'Tuyển sinh IELTS · Tháng 07/2026',
    product: {
      id: 'ielts-foundation-55',
      name: 'IELTS Foundation 5.5',
      description: 'Lộ trình 12 tuần cho học viên đầu vào IELTS 3.0–3.5.',
      price: 3900000,
      images: ['/images/education/teacher-laptop.webp'],
      createdAt,
    },
    assets: [
      { id: 1, title: 'Host AI — IELTS', duration: '1 ảnh', icon: ImageIcon, active: true, type: 'image', productLabel: 'Ảnh live', tier: 'goc', thumbnail: '/images/education/ai-advisor-live-v1.webp' },
      { id: 2, title: 'IELTS Foundation 5.5', duration: '3 ảnh', icon: ImageIcon, type: 'image', productLabel: 'Khóa học', thumbnail: '/images/education/teacher-laptop.webp' },
      { id: 3, title: 'Lịch khai giảng 28/07', duration: '2 ảnh', icon: Tag, type: 'image', productLabel: 'Khai giảng', thumbnail: '/images/education/language-classroom.webp' },
      { id: 4, title: 'Q&A đầu vào', duration: '45s', icon: BarChart3, bars: false, type: 'video', productLabel: 'FAQ', thumbnail: '/images/education/teacher-laptop.webp' },
      { id: 5, title: 'Trailer trung tâm', duration: '01:20', icon: Clapperboard, muted: true, type: 'video', productLabel: 'Giới thiệu', thumbnail: '/images/education/language-classroom.webp' },
      { id: 6, title: 'Học phí & ưu đãi', duration: '5 ảnh', icon: ShoppingBag, type: 'image', productLabel: 'Tuyển sinh', thumbnail: '/images/education/teacher-laptop.webp' },
    ],
    comments: [
      'Em mất gốc thì có học lớp này được không ạ?',
      'Học phí khóa này bao nhiêu vậy trung tâm?',
      'Lớp sắp tới khai giảng ngày nào ạ?',
      'Có lớp học cuối tuần không trung tâm?',
      'Mình muốn đăng ký kiểm tra đầu vào ạ',
      'Khóa này có buổi học thử không?',
    ],
    manualQuestions: [
      'Em mất gốc thì có học lớp này được không?',
      'Lớp sắp tới khai giảng ngày nào ạ?',
      'Mình muốn đăng ký học thử thì làm sao?',
    ],
    tickerText: 'IELTS FOUNDATION 5.5 · KHAI GIẢNG 28/07 · KIỂM TRA ĐẦU VÀO MIỄN PHÍ · ĐĂNG KÝ HỌC THỬ',
    schedule: { startDate: '28/07/2026', classTime: 'Thứ 3-5-7, 19:00–20:30' },
    learningFormat: 'Học trực tiếp tại trung tâm và có ca cuối tuần',
    outcome: 'Khóa học xây nền tảng và hướng tới mục tiêu IELTS 5.5.',
    approvedDataStatus: 'Đã duyệt dữ liệu',
    previewThumbnail: '/images/education/ai-advisor-live-v1.webp',
    previewModelName: 'Tư vấn viên AI tuyển sinh IELTS',
  },
  {
    id: 'korean-august-2026',
    name: 'Tuyển sinh tiếng Hàn tháng 8',
    subtitle: 'Tuyển sinh tiếng Hàn · Tháng 08/2026',
    product: {
      id: 'topik-i-beginner',
      name: 'TOPIK I — Tiếng Hàn sơ cấp',
      description: 'Khóa 36 buổi dành cho người mới bắt đầu, có lớp cuối tuần.',
      price: 2800000,
      images: ['/images/education/language-classroom.webp'],
      createdAt,
    },
    assets: [
      { id: 101, title: 'Giới thiệu TOPIK I', duration: '01:10', icon: Clapperboard, active: true, type: 'video', productLabel: 'Giới thiệu', thumbnail: '/images/education/language-classroom.webp' },
      { id: 102, title: 'Lộ trình cho người mới bắt đầu', duration: '4 ảnh', icon: ImageIcon, type: 'image', productLabel: 'Lộ trình', thumbnail: '/images/education/teacher-laptop.webp' },
      { id: 103, title: 'Lịch khai giảng 10/08', duration: '2 ảnh', icon: Tag, type: 'image', productLabel: 'Khai giảng', thumbnail: '/images/education/language-classroom.webp' },
      { id: 104, title: 'Học phí & ưu đãi', duration: '3 ảnh', icon: ShoppingBag, type: 'image', productLabel: 'Tuyển sinh', thumbnail: '/images/education/teacher-laptop.webp' },
      { id: 105, title: 'Lớp tiếng Hàn cuối tuần', duration: '42s', icon: Clapperboard, type: 'video', productLabel: 'Cuối tuần', thumbnail: '/images/education/language-classroom.webp' },
      { id: 106, title: 'Kiểm tra trình độ đầu vào', duration: '1 ảnh', icon: BarChart3, type: 'image', productLabel: 'Đầu vào', thumbnail: '/images/education/teacher-laptop.webp' },
    ],
    comments: [
      'Em chưa biết tiếng Hàn thì có học được không?',
      'Khóa TOPIK I học phí bao nhiêu ạ?',
      'Lớp tiếng Hàn khai giảng ngày nào?',
      'Trung tâm có lớp cuối tuần không?',
      'Học xong khóa này có thi được TOPIK I không?',
      'Em muốn đăng ký học thử thì làm thế nào?',
    ],
    manualQuestions: [
      'Em chưa biết tiếng Hàn thì có học được không?',
      'Khóa TOPIK I học phí bao nhiêu ạ?',
      'Trung tâm có lớp cuối tuần không?',
    ],
    tickerText: 'TOPIK I — TIẾNG HÀN SƠ CẤP · KHAI GIẢNG 10/08/2026 · THỨ 2-4-6, 19:00–20:30 · CÓ LỚP CUỐI TUẦN',
    schedule: { startDate: '10/08/2026', classTime: 'Thứ 2-4-6, 19:00–20:30' },
    learningFormat: 'Học trực tiếp và có lớp cuối tuần',
    outcome: 'Sau khóa học, học viên có nền tảng để ôn luyện và dự thi TOPIK I.',
    approvedDataStatus: 'Đã duyệt dữ liệu',
    previewThumbnail: '/images/education/language-classroom.webp',
    previewModelName: 'Tư vấn viên AI tuyển sinh tiếng Hàn',
  },
]

export const DEFAULT_CAMPAIGN_ID = LIVE_CAMPAIGNS[0].id
