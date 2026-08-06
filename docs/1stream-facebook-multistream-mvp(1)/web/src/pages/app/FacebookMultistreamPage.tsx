import { useEffect, useMemo, useState } from 'react'
import { Check, Facebook, Radio, Square, Video } from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Textarea } from '@/components/ui/textarea'
import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'
import { toast } from '@/components/ui/sonner'
import {
  createFacebookLiveSession,
  getFacebookChannels,
  stopFacebookLiveSession,
  type FacebookChannel,
  type FacebookLiveSession,
} from '@/lib/facebookApi'

export function FacebookMultistreamPage() {
  const [channels, setChannels] = useState<FacebookChannel[]>([])
  const [selected, setSelected] = useState<string[]>([])
  const [sourceUrl, setSourceUrl] = useState('')
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [session, setSession] = useState<FacebookLiveSession | null>(null)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    getFacebookChannels()
      .then(setChannels)
      .catch((error) =>
        toast.error(error instanceof Error ? error.message : 'Không tải được Facebook Page')
      )
  }, [])

  const selectedChannels = useMemo(
    () => channels.filter((channel) => selected.includes(channel.channel_id)),
    [channels, selected]
  )

  function toggle(channelId: string) {
    setSelected((items) =>
      items.includes(channelId)
        ? items.filter((item) => item !== channelId)
        : [...items, channelId]
    )
  }

  async function start() {
    if (selected.length < 2) {
      toast.error('Chọn ít nhất hai Facebook Page')
      return
    }
    setSubmitting(true)
    try {
      const created = await createFacebookLiveSession({
        channel_ids: selected,
        source_url: sourceUrl,
        title,
        description,
      })
      setSession(created)
      toast.success('Đã bắt đầu Facebook Multistream')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Không tạo được phiên live')
    } finally {
      setSubmitting(false)
    }
  }

  async function stop() {
    if (!session) return
    setSubmitting(true)
    try {
      const stopped = await stopFacebookLiveSession(session.session_id)
      setSession(stopped)
      toast.success('Đã dừng phiên live')
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Không dừng được phiên live')
    } finally {
      setSubmitting(false)
    }
  }

  const isStreaming = session?.status === 'streaming'

  return (
    <div>
      <PageHeader
        title="Facebook Multistream"
        description="Phát cùng một nguồn video lên tối thiểu hai Facebook Page."
      />

      <div className="grid gap-6 xl:grid-cols-[1.1fr_.9fr]">
        <Card>
          <CardContent className="space-y-6 p-6">
            <div>
              <div className="mb-3 flex items-center justify-between">
                <Label>1. Chọn Facebook Page</Label>
                <Badge variant={selected.length >= 2 ? 'success' : 'secondary'}>
                  {selected.length} đã chọn
                </Badge>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                {channels.map((channel) => {
                  const active = selected.includes(channel.channel_id)
                  return (
                    <button
                      key={channel.channel_id}
                      type="button"
                      onClick={() => toggle(channel.channel_id)}
                      disabled={isStreaming}
                      className={cn(
                        'relative flex items-center gap-3 rounded-xl border-2 p-4 text-left transition',
                        active
                          ? 'border-blue-600 bg-blue-600/10'
                          : 'border-border hover:border-blue-500/50'
                      )}
                    >
                      <span className="grid h-10 w-10 place-items-center rounded-lg bg-blue-600 text-white">
                        <Facebook className="h-5 w-5" />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-semibold">{channel.page_name}</p>
                        <p className="truncate text-xs text-muted-foreground">
                          {channel.facebook_page_id}
                        </p>
                      </div>
                      {active && (
                        <span className="grid h-5 w-5 place-items-center rounded-full bg-blue-600 text-white">
                          <Check className="h-3 w-3" />
                        </span>
                      )}
                    </button>
                  )
                })}
              </div>
              {channels.length < 2 && (
                <p className="mt-3 text-sm text-amber-500">
                  Cần kết nối thêm Facebook Page trước khi bắt đầu.
                </p>
              )}
            </div>

            <div className="space-y-2">
              <Label htmlFor="source-url">2. URL nguồn video</Label>
              <Input
                id="source-url"
                type="url"
                placeholder="https://.../video.mp4 hoặc URL nguồn FFmpeg đọc được"
                value={sourceUrl}
                onChange={(event) => setSourceUrl(event.target.value)}
                disabled={isStreaming}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="live-title">3. Tiêu đề live</Label>
              <Input
                id="live-title"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                disabled={isStreaming}
              />
            </div>

            <div className="space-y-2">
              <Label htmlFor="live-description">Mô tả</Label>
              <Textarea
                id="live-description"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                disabled={isStreaming}
              />
            </div>

            {isStreaming ? (
              <Button variant="destructive" onClick={() => void stop()} disabled={submitting}>
                <Square className="h-4 w-4" /> Dừng toàn bộ
              </Button>
            ) : (
              <Button
                variant="brand"
                onClick={() => void start()}
                disabled={
                  submitting ||
                  selected.length < 2 ||
                  !sourceUrl.trim() ||
                  !title.trim()
                }
              >
                <Radio className="h-4 w-4" /> Bắt đầu trên {selected.length} Page
              </Button>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-6">
            <h2 className="flex items-center gap-2 font-semibold">
              <Video className="h-5 w-5" /> Trạng thái phiên
            </h2>
            {!session ? (
              <p className="mt-4 text-sm leading-6 text-muted-foreground">
                Chưa có phiên. Sau khi bắt đầu, trạng thái từng Facebook Page sẽ xuất
                hiện tại đây.
              </p>
            ) : (
              <div className="mt-4 space-y-3">
                <Badge variant={isStreaming ? 'success' : 'secondary'}>
                  {session.status}
                </Badge>
                {session.destinations.map((destination) => (
                  <div
                    key={destination.channel_id}
                    className="rounded-xl border border-border p-4"
                  >
                    <div className="flex items-center justify-between gap-3">
                      <p className="font-medium">{destination.page_name}</p>
                      <Badge variant={destination.status === 'streaming' ? 'success' : 'secondary'}>
                        {destination.status}
                      </Badge>
                    </div>
                    {destination.error && (
                      <p className="mt-2 text-xs text-red-400">{destination.error}</p>
                    )}
                  </div>
                ))}
              </div>
            )}

            {selectedChannels.length >= 2 && !session && (
              <div className="mt-6 rounded-xl bg-secondary/60 p-4">
                <p className="text-xs font-medium text-muted-foreground">Sẽ phát đến</p>
                <p className="mt-2 text-sm">
                  {selectedChannels.map((channel) => channel.page_name).join(' · ')}
                </p>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
