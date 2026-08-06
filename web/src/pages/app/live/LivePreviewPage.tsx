import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import {
  Flame,
  ImageIcon,
  Plus,
  Radio,
  Settings2,
  SlidersHorizontal,
  Sparkles,
  Upload,
  Video,
  Zap,
} from 'lucide-react'

import { usePlatformStore } from '@/store/platformStore'
import { useSubscriptionStore } from '@/store/subscriptionStore'
import type { PlatformId } from '@/types'
import {
  type CameraFilter,
  type ChatItem,
  type ContentAsset,
  toChatItem,
} from './live-preview.lib'
import { DEFAULT_CAMPAIGN_ID, LIVE_CAMPAIGNS } from './live-campaigns.data'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import type { LivePreviewOutletContext } from '@/components/layout/LivePreviewLayout'
import { AssetCard } from './components/AssetCard'
import { LeadCard } from './components/LeadCard'
import { LiveControlsPanel } from './components/LiveControlsPanel'
import { LivePhoneFrame } from './components/LivePhoneFrame'
import { LiveChatPanel } from './components/LiveChatPanel'
import { ProUpsellModal } from './components/ProUpsellModal'
import type { ProFeatureId } from './components/ProTooltip'

const DEFAULT_PREVIEW_VIDEO_SRC = '/images/education/final_video.mp4'

export function LivePreviewPage() {
  const platforms = usePlatformStore((s) => s.platforms)
  const { setCampaignSubtitle } = useOutletContext<LivePreviewOutletContext>()
  const [activeCampaignId, setActiveCampaignId] = useState(DEFAULT_CAMPAIGN_ID)
  const campaign = LIVE_CAMPAIGNS.find((item) => item.id === activeCampaignId) ?? LIVE_CAMPAIGNS[0]
  const product = campaign.product

  const [isLive, setIsLive] = useState(true)
  const [isWebcamActive, setIsWebcamActive] = useState(false)
  const [activeFilter, setActiveFilter] = useState<CameraFilter>('none')
  const [micGain, setMicGain] = useState(78)
  const [isGenerating, setIsGenerating] = useState(false)
  const [assetTab, setAssetTab] = useState<'all' | 'video' | 'image'>('all')

  const [showWatermark, setShowWatermark] = useState(true)
  const [showTicker, setShowTicker] = useState(true)
  const [showSentimentCard, setShowSentimentCard] = useState(true)

  const [copilotStatus, setCopilotStatus] = useState<string | null>(null)
  const [liveChannelIds, setLiveChannelIds] = useState<PlatformId[]>([])
  const [showControls, setShowControls] = useState(false)
  const [activePlaybackSrc, setActivePlaybackSrc] = useState<string | null>(DEFAULT_PREVIEW_VIDEO_SRC)

  const subscription = useSubscriptionStore((s) => s.subscription)
  const isPro = subscription?.planId === 'pro'
  const [proModalOpen, setProModalOpen] = useState(false)
  const [proModalFeature, setProModalFeature] = useState<ProFeatureId | null>(null)
  const [proPhoneVisible, setProPhoneVisible] = useState(false)

  function openProModal(feature: ProFeatureId) {
    setProModalFeature(feature)
    setProModalOpen(true)
  }

  const [assets, setAssets] = useState<ContentAsset[]>(() => [...campaign.assets])
  const [comments, setComments] = useState<ChatItem[]>(() =>
    campaign.comments.slice(0, 4).map((text, index) => toChatItem(text, index, campaign))
  )
  const latestCommentId = comments.at(-1)?.id
  const previousCommentIdRef = useRef(latestCommentId)
  const [isChatNearBottom, setIsChatNearBottom] = useState(true)
  const [newCommentCount, setNewCommentCount] = useState(0)
  const [question, setQuestion] = useState('')
  const commentIndexRef = useRef(4)
  const chatListRef = useRef<HTMLDivElement>(null)
  const videoRef = useRef<HTMLVideoElement>(null)

  const uploadRef = useRef<HTMLInputElement>(null)

  function handleUploadAsset(files: FileList | null) {
    if (!files || files.length === 0) return
    const file = files[0]
    const src = URL.createObjectURL(file)
    const isVideo = file.type.startsWith('video/')
    const newAsset: ContentAsset = {
      id: Date.now(),
      title: file.name.replace(/\.[^.]+$/, ''),
      duration: isVideo ? 'Video' : '1 ảnh',
      icon: isVideo ? Video : ImageIcon,
      type: isVideo ? 'video' : 'image',
      productLabel: 'Kho',
      thumbnail: isVideo ? '' : src,
      videoSrc: isVideo ? src : undefined,
    }
    setAssets((prev) => [newAsset, ...prev])
  }

  const hotLeads = useMemo(
    () => comments.filter((item) => item.sentiment === 'hot').slice(-3).reverse(),
    [comments]
  )

  // --- Effects ---

  useEffect(() => {
    if (isWebcamActive && isLive) {
      navigator.mediaDevices?.getUserMedia({ video: true, audio: true })
        .then((stream) => {
          if (videoRef.current) {
            videoRef.current.srcObject = stream
            void videoRef.current.play()
          }
        })
        .catch((error) => {
          console.error('Lỗi truy cập máy ảnh / microphone:', error)
          setIsWebcamActive(false)
        })
    } else if (videoRef.current?.srcObject) {
      const stream = videoRef.current.srcObject as MediaStream
      stream.getTracks().forEach((track) => track.stop())
      videoRef.current.srcObject = null
    }
  }, [isWebcamActive, isLive])

  useEffect(() => {
    if (!isLive) return
    const timer = window.setInterval(() => {
      const current = commentIndexRef.current
      const text = campaign.comments[current % campaign.comments.length]
      setComments((items) => [...items.slice(-10), toChatItem(text, current, campaign)])
      commentIndexRef.current = current + 1
    }, 2600)
    return () => window.clearInterval(timer)
  }, [campaign, isLive])

  useEffect(() => {
    setCampaignSubtitle(campaign.subtitle)
  }, [campaign.subtitle, setCampaignSubtitle])

  useLayoutEffect(() => {
    const chatList = chatListRef.current
    const isNewComment = previousCommentIdRef.current !== latestCommentId

    if (chatList && isChatNearBottom) {
      chatList.scrollTop = chatList.scrollHeight
      setNewCommentCount(0)
    } else if (isNewComment) {
      setNewCommentCount((count) => count + 1)
    }

    previousCommentIdRef.current = latestCommentId
  }, [latestCommentId, isChatNearBottom])

  function handleChatScroll() {
    const chatList = chatListRef.current
    if (!chatList) return
    const distanceFromBottom = chatList.scrollHeight - chatList.scrollTop - chatList.clientHeight
    const nearBottom = distanceFromBottom <= 80
    setIsChatNearBottom(nearBottom)
    if (nearBottom) setNewCommentCount(0)
  }

  function scrollToLatestComment() {
    const chatList = chatListRef.current
    if (!chatList) return
    chatList.scrollTo({ top: chatList.scrollHeight, behavior: 'smooth' })
    setIsChatNearBottom(true)
    setNewCommentCount(0)
  }

  // --- Handlers ---

  function submitQuestion(text = question) {
    const trimmed = text.trim()
    if (!trimmed) return
    setComments((items) => [...items.slice(-10), toChatItem(trimmed, Date.now(), campaign)])
    setQuestion('')
  }

  function handleCopilotCommand(commandLabel: string, promptText: string) {
    setCopilotStatus(`Host AI đang nhận lệnh: "${commandLabel}"`)
    const id = Date.now()
    setTimeout(() => {
      setCopilotStatus(`AI Host đang nói: "[Hệ thống AI xử lý kịch bản: ${commandLabel}]"`)
      setComments((items) => [
        ...items.slice(-10),
        { id, name: '1Stream Co-Pilot', text: `[HỆ THỐNG ĐÃ KÍCH HOẠT]: ${commandLabel}`, intent: 'Kịch bản tuyển sinh', answer: `1Stream đang phát nội dung đã duyệt: ${promptText.slice(0, 88)}...`, sentiment: 'warm' },
      ])
    }, 1500)
    setTimeout(() => setCopilotStatus(null), 6000)
  }

  function generateVideo() {
    const nextAsset: ContentAsset = { id: Date.now(), title: 'Video AI Tạo Mới', duration: 'Đang tạo...', icon: Video, muted: true, isCreating: true, type: 'video', productLabel: 'AI sinh', gradientFrom: '#1a1040', gradientTo: '#0d1025' }
    setIsGenerating(true)
    setAssets((items) => [nextAsset, ...items])
    window.setTimeout(() => {
      setIsGenerating(false)
      setAssets((items) => items.map((item) => item.id === nextAsset.id ? { ...item, duration: '32s', muted: false, bars: true, isCreating: false } : item))
    }, 1800)
  }

  function generateLiveFromAssets() {
    const nextAsset: ContentAsset = { id: Date.now(), title: 'Video Live từ kho', duration: 'Đang ghép...', icon: Video, muted: true, isCreating: true, type: 'video', productLabel: 'Từ kho', gradientFrom: '#1a0040', gradientTo: '#0d0025' }
    setIsGenerating(true)
    setAssets((items) => [nextAsset, ...items])
    window.setTimeout(() => {
      setIsGenerating(false)
      setAssets((items) => items.map((item) => item.id === nextAsset.id ? { ...item, duration: '55s', muted: false, bars: true, isCreating: false, active: false } : item))
    }, 2200)
  }

  function generateFromSource(source: ContentAsset) {
    const label = source.type === 'image' ? 'Video từ ảnh' : 'Remix từ clip'
    const nextAsset: ContentAsset = {
      id: Date.now(),
      title: `${label}: ${source.title}`,
      duration: 'Đang tạo...',
      icon: Video,
      muted: true,
      isCreating: true,
      type: 'video',
      productLabel: 'Từ nguồn',
      thumbnail: source.thumbnail,
    }
    setIsGenerating(true)
    setAssets((items) => [nextAsset, ...items])
    window.setTimeout(() => {
      setIsGenerating(false)
      setAssets((items) =>
        items.map((item) =>
          item.id === nextAsset.id
            ? { ...item, duration: '28s', muted: false, bars: true, isCreating: false }
            : item
        )
      )
    }, 2000)
  }

  function toggleChannel(id: PlatformId) {
    setLiveChannelIds((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id])
  }

  function switchCampaign(id: string) {
    const nextCampaign = LIVE_CAMPAIGNS.find((item) => item.id === id)
    if (!nextCampaign) return
    setActiveCampaignId(id)
    setAssets([...nextCampaign.assets])
    setComments(nextCampaign.comments.slice(0, 4).map((text, index) => toChatItem(text, index, nextCampaign)))
    setAssetTab('all')
    setQuestion('')
    commentIndexRef.current = 4
  }

  // --- Render ---

  return (
    <div className="h-full w-full overflow-hidden bg-[#f3f5f8] text-slate-950">
      <div className="flex h-full w-full overflow-hidden">

        {/* LEFT COLUMN */}
        <aside className="hidden h-full min-h-0 w-[324px] shrink-0 select-none flex-col border-r border-slate-200 bg-white xl:flex">

          {/* Campaign summary */}
          <div className="shrink-0 border-b border-slate-200 px-4 py-4">
            <div className="flex items-center gap-2.5">
              <div className="grid h-9 w-9 place-items-center rounded-xl bg-blue-50">
                <Zap className="h-4 w-4 text-blue-700" fill="currentColor" />
              </div>
              <div className="min-w-0 flex-1">
                <Select value={activeCampaignId} onValueChange={switchCampaign}>
                  <SelectTrigger
                    className="h-7 border-0 bg-transparent px-0 text-left text-sm font-black shadow-none focus:ring-0 [&>svg]:h-3.5 [&>svg]:w-3.5 [&>svg]:text-blue-700"
                    aria-label="Chọn chiến dịch tuyển sinh"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent className="rounded-xl border-slate-200">
                    {LIVE_CAMPAIGNS.map((item) => (
                      <SelectItem key={item.id} value={item.id} className="rounded-lg py-2.5 font-semibold">
                        {item.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <div className="flex items-center gap-2 mt-0.5">
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[9px] font-semibold text-slate-500">{assets.length} tài sản</span>
                  <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[9px] font-bold text-emerald-700">{campaign.approvedDataStatus}</span>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setShowControls(!showControls)}
                title="Điều khiển nâng cao"
                className={`grid h-8 w-8 place-items-center rounded-lg border transition ${showControls ? 'border-blue-300 bg-blue-50 text-blue-700' : 'border-slate-200 text-slate-500 hover:bg-slate-50 hover:text-slate-900'}`}
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          {showControls && (
            <LiveControlsPanel
              activeFilter={activeFilter}
              setActiveFilter={setActiveFilter}
              micGain={micGain}
              setMicGain={setMicGain}
              showWatermark={showWatermark}
              setShowWatermark={setShowWatermark}
              showTicker={showTicker}
              setShowTicker={setShowTicker}
              showSentimentCard={showSentimentCard}
              setShowSentimentCard={setShowSentimentCard}
              onCopilotCommand={handleCopilotCommand}
              isPro={isPro}
              onOpenProModal={openProModal}
            />
          )}

          {/* KHO NỘI DUNG */}
          <div className="flex flex-col min-h-0 flex-1 overflow-hidden">

            {/* Section header + filter tabs */}
            <div className="shrink-0 space-y-2.5 px-4 pb-3 pt-4">
              <div className="flex items-center justify-between">
                <div><span className="text-[10px] font-black uppercase tracking-[.16em] text-slate-500">Kho nội dung</span><p className="mt-0.5 text-[10px] text-slate-400">Tài sản đã duyệt cho phiên này</p></div>
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => uploadRef.current?.click()}
                    title="Tải lên ảnh / video"
                    className="flex items-center gap-1 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-2 py-1.5 text-[9px] font-bold text-slate-500 transition hover:border-blue-400 hover:text-blue-700"
                  >
                    <Upload className="h-3 w-3" /> Tải lên
                  </button>
                  <input
                    ref={uploadRef}
                    type="file"
                    accept="image/*,video/*"
                    className="hidden"
                    onChange={(e) => { handleUploadAsset(e.target.files); e.target.value = '' }}
                  />
                  <Settings2 className="h-3.5 w-3.5 text-muted-foreground cursor-pointer hover:text-foreground" />
                </div>
              </div>
              <div className="flex gap-1">
                {(['all', 'video', 'image'] as const).map((tab) => {
                  const label = tab === 'all' ? 'Tất cả' : tab === 'video' ? 'Video' : 'Ảnh'
                  const count = tab === 'all' ? assets.length : assets.filter(a => a.type === tab).length
                  return (
                    <button key={tab} type="button" onClick={() => setAssetTab(tab)}
                      className={`flex items-center gap-1 rounded-full px-3 py-1 text-[10px] font-bold transition ${assetTab === tab ? 'bg-slate-950 text-white shadow-sm' : 'bg-slate-100 text-slate-500 hover:text-slate-900'}`}
                    >
                      {label} <span className="opacity-70">{count}</span>
                    </button>
                  )
                })}
              </div>
            </div>

            {/* 2-column asset grid */}
            <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-2 scrollbar-thin">
              <div className="grid grid-cols-2 gap-2.5">
                {assets
                  .filter(a => assetTab === 'all' || a.type === assetTab)
                  .map((asset) => (
                    <AssetCard
                      key={asset.id}
                      asset={asset}
                      onGenerateFromSource={() => generateFromSource(asset)}
                    />
                  ))}
              </div>
            </div>

            {/* AI generation options */}
            <div className="shrink-0 space-y-2 border-t border-slate-200 bg-slate-50/70 px-4 py-3.5">
              <div><span className="text-[9px] font-black uppercase tracking-[.16em] text-slate-500">Tạo nội dung AI</span><p className="mt-0.5 text-[10px] text-slate-400">Chọn cách dựng từ kho hiện tại</p></div>
              <div className="grid grid-cols-3 gap-2">
                {/* Quick composition */}
                <button
                  type="button"
                  onClick={isGenerating ? undefined : generateLiveFromAssets}
                  disabled={isGenerating}
                  className="flex flex-col items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2 py-2.5 transition hover:border-slate-400 disabled:opacity-50"
                >
                  <Zap className="h-3.5 w-3.5 text-foreground" />
                  <span className="text-[9px] font-bold text-slate-700 leading-tight">Ghép nhanh</span>
                </button>
                {/* AI video */}
                <button
                  type="button"
                  onClick={generateVideo}
                  className="flex flex-col items-center gap-1.5 rounded-xl border border-blue-300 bg-blue-50 px-2 py-2.5 transition hover:bg-blue-100"
                >
                  <Plus className="h-3.5 w-3.5 text-blue-700" />
                  <span className="text-[9px] font-bold text-blue-700 leading-tight">Video AI</span>
                </button>
                {/* Advanced output */}
                <button
                  type="button"
                  onClick={isPro ? generateVideo : () => openProModal('video-ai')}
                  className="flex flex-col items-center gap-1.5 rounded-xl border border-amber-300 bg-amber-50 px-2 py-2.5 transition hover:bg-amber-100"
                >
                  <Sparkles className="h-3.5 w-3.5 text-amber-700" />
                  <span className="text-[9px] font-bold text-amber-700 leading-tight">Nâng cao</span>
                </button>
              </div>
            </div>
          </div>

          {/* Hot Leads */}
          <div className="shrink-0 border-t border-slate-200 px-4 py-3.5">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[10px] font-extrabold uppercase tracking-widest text-muted-foreground flex items-center gap-1.5">
                <Flame className="h-3.5 w-3.5 text-amber-500" /> Lead cần ưu tiên
              </span>
              <span className="text-[10px] font-bold text-primary">Top {hotLeads.length}</span>
            </div>
            {hotLeads.length === 0 ? (
              <p className="py-2 text-center text-[11px] text-slate-400">Chưa phát hiện nhu cầu tư vấn</p>
            ) : (
              <div className="space-y-1.5">
                {hotLeads.map((lead) => <LeadCard key={`${lead.id}-lead`} lead={lead} />)}
              </div>
            )}
          </div>
        </aside>

        {/* MIDDLE: PHONE PREVIEW */}
        <LivePhoneFrame
          isLive={isLive}
          isWebcamActive={isWebcamActive}
          activeFilter={activeFilter}
          previewThumbnail={campaign.previewThumbnail}
          previewModelName={campaign.previewModelName}
          showWatermark={showWatermark}
          showTicker={showTicker && isLive}
          showSentimentCard={showSentimentCard}
          copilotStatus={copilotStatus}
          isGenerating={isGenerating}
          micGain={micGain}
          product={product}
          tickerText={campaign.tickerText}
          topComment={hotLeads[0]}
          viewers={comments.length * 37 + 412}
          videoRef={videoRef}
          activePlaybackSrc={activePlaybackSrc}
          onStart={() => { setIsLive(true); setIsWebcamActive(false); setActivePlaybackSrc(DEFAULT_PREVIEW_VIDEO_SRC) }}
          onWebcam={() => { setIsLive(true); setIsWebcamActive(true); setActivePlaybackSrc(null) }}
          onGenerate={generateVideo}
          onToggleLive={() => { const next = !isLive; setIsLive(next); if (!next) setIsWebcamActive(false) }}
          isPro={isPro}
          proPhoneVisible={proPhoneVisible}
          onToggleProPhone={() => setProPhoneVisible((v) => !v)}
          onOpenProModal={() => openProModal('video-ai')}
        />

        {/* RIGHT: CHAT */}
        <LiveChatPanel
          platforms={platforms}
          liveChannelIds={liveChannelIds}
          onToggleChannel={toggleChannel}
          comments={comments}
          manualQuestions={campaign.manualQuestions}
          chatListRef={chatListRef}
          newCommentCount={newCommentCount}
          onChatScroll={handleChatScroll}
          onScrollToLatest={scrollToLatestComment}
          question={question}
          onQuestionChange={setQuestion}
          onSubmitQuestion={submitQuestion}
          isPro={isPro}
          onOpenProModal={openProModal}
        />
      </div>
      <ProUpsellModal
        open={proModalOpen}
        onClose={() => setProModalOpen(false)}
        feature={proModalFeature}
      />
    </div>
  )
}
