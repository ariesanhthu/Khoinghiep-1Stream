import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  AlertTriangle,
  CheckCircle2,
  CircleUserRound,
  LinkIcon,
  RefreshCw,
  Trash2,
} from 'lucide-react'
import { PageHeader } from '@/components/common/PageHeader'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { toast } from '@/components/ui/sonner'
import {
  disconnectFacebookChannel,
  getFacebookChannels,
  startFacebookOAuth,
  type FacebookChannel,
  type FacebookChannelStatus,
} from '@/lib/facebookApi'

const STATUS_LABELS: Record<FacebookChannelStatus, string> = {
  ready: 'Sẵn sàng',
  permission_error: 'Thiếu quyền tạo nội dung',
  token_expired: 'Token hết hạn',
  disconnected: 'Đã ngắt',
}

export function FacebookChannelsPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [channels, setChannels] = useState<FacebookChannel[]>([])
  const [loading, setLoading] = useState(true)
  const [connecting, setConnecting] = useState(false)

  const loadChannels = useCallback(async () => {
    setLoading(true)
    try {
      setChannels(await getFacebookChannels())
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Không tải được Facebook Page')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void loadChannels()
  }, [loadChannels])

  useEffect(() => {
    const result = searchParams.get('facebook')
    if (result === 'connected') {
      const count = searchParams.get('count') ?? '0'
      const ready = searchParams.get('ready') ?? count
      toast.success(`Đã nhận ${count} Page từ Facebook, ${ready} Page sẵn sàng`)
      setSearchParams({}, { replace: true })
    } else if (result === 'error') {
      toast.error('Kết nối Facebook không thành công hoặc đã bị hủy')
      setSearchParams({}, { replace: true })
    }
  }, [searchParams, setSearchParams])

  async function connect() {
    setConnecting(true)
    try {
      await startFacebookOAuth()
    } catch (error) {
      setConnecting(false)
      toast.error(error instanceof Error ? error.message : 'Không mở được Facebook OAuth')
    }
  }

  async function disconnect(channel: FacebookChannel) {
    try {
      await disconnectFacebookChannel(channel.channel_id)
      setChannels((items) =>
        items.filter((item) => item.channel_id !== channel.channel_id)
      )
      toast.success(`Đã ngắt ${channel.page_name}`)
    } catch (error) {
      toast.error(error instanceof Error ? error.message : 'Ngắt kết nối thất bại')
    }
  }

  return (
    <div>
      <PageHeader
        title="Facebook Page"
        description="Kết nối nhiều Page, kể cả Page thuộc các tài khoản Facebook quản trị khác nhau."
      />

      <div className="mb-5 flex flex-wrap gap-3">
        <Button variant="brand" onClick={connect} disabled={connecting}>
          <LinkIcon className="h-4 w-4" />
          {connecting ? 'Đang chuyển hướng...' : 'Kết nối thêm Facebook'}
        </Button>
        <Button variant="outline" onClick={() => void loadChannels()} disabled={loading}>
          <RefreshCw className={loading ? 'h-4 w-4 animate-spin' : 'h-4 w-4'} />
          Làm mới
        </Button>
      </div>

      <Card className="mb-5 border-blue-500/30 bg-blue-500/5">
        <CardContent className="p-4 text-sm leading-6 text-muted-foreground">
          Mỗi lần OAuth sẽ bổ sung hoặc làm mới các Page, không ghi đè những Page đã
          nối bằng tài khoản khác. Page access token chỉ được lưu mã hóa ở backend.
          Khi thêm tài khoản thứ hai, hãy chọn đăng nhập bằng tài khoản khác trên màn
          hình Facebook.
        </CardContent>
      </Card>

      {channels.length === 0 && !loading ? (
        <Card>
          <CardContent className="flex min-h-52 flex-col items-center justify-center text-center">
            <CircleUserRound className="h-10 w-10 text-blue-600" />
            <p className="mt-4 font-semibold">Chưa có Facebook Page</p>
            <p className="mt-1 max-w-md text-sm text-muted-foreground">
              Kết nối ít nhất hai Page trước khi tạo phiên Facebook Multistream.
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {channels.map((channel) => {
            const ready = channel.status === 'ready'
            return (
              <Card key={channel.channel_id}>
                <CardContent className="flex items-center gap-4 p-5">
                  {channel.page_picture_url ? (
                    <img
                      src={channel.page_picture_url}
                      alt=""
                      className="h-12 w-12 rounded-xl object-cover"
                    />
                  ) : (
                    <span className="grid h-12 w-12 place-items-center rounded-xl bg-blue-600 text-white">
                      <CircleUserRound className="h-6 w-6" />
                    </span>
                  )}
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-semibold">{channel.page_name}</p>
                    <p className="truncate text-xs text-muted-foreground">
                      Page ID: {channel.facebook_page_id}
                    </p>
                    <Badge variant={ready ? 'success' : 'warning'} className="mt-2 gap-1">
                      {ready ? (
                        <CheckCircle2 className="h-3 w-3" />
                      ) : (
                        <AlertTriangle className="h-3 w-3" />
                      )}
                      {STATUS_LABELS[channel.status]}
                    </Badge>
                  </div>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => void disconnect(channel)}
                    aria-label={`Ngắt ${channel.page_name}`}
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </CardContent>
              </Card>
            )
          })}
        </div>
      )}
    </div>
  )
}
