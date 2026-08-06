export type FacebookChannelStatus =
  | 'ready'
  | 'permission_error'
  | 'token_expired'
  | 'disconnected'

export interface FacebookChannel {
  channel_id: string
  workspace_id: string
  facebook_page_id: string
  page_name: string
  page_picture_url?: string | null
  status: FacebookChannelStatus
  connected_at: string
  updated_at: string
}

export interface FacebookLiveDestination {
  channel_id: string
  facebook_page_id: string
  page_name: string
  live_video_id?: string | null
  status: 'creating' | 'ready' | 'streaming' | 'failed' | 'stopped'
  error?: string | null
}

export interface FacebookLiveSession {
  session_id: string
  workspace_id: string
  source_url: string
  title: string
  description: string
  status:
    | 'preparing'
    | 'streaming'
    | 'partial_failure'
    | 'failed'
    | 'stopping'
    | 'stopped'
  destinations: FacebookLiveDestination[]
  created_at: string
  updated_at: string
}

const API_BASE =
  import.meta.env.VITE_FACEBOOK_GATEWAY_URL ?? 'http://localhost:8003'
export const DEMO_WORKSPACE_ID =
  import.meta.env.VITE_WORKSPACE_ID ?? 'demo'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...init?.headers,
    },
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    throw new Error(payload?.detail ?? `Request failed (${response.status})`)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export async function getFacebookChannels(): Promise<FacebookChannel[]> {
  const payload = await request<{ items: FacebookChannel[] }>(
    `/api/v1/facebook/channels?workspace_id=${encodeURIComponent(DEMO_WORKSPACE_ID)}`
  )
  return payload.items
}

export async function startFacebookOAuth(): Promise<void> {
  const payload = await request<{ authorization_url: string }>(
    `/api/v1/facebook/oauth/start?workspace_id=${encodeURIComponent(DEMO_WORKSPACE_ID)}`
  )
  window.location.assign(payload.authorization_url)
}

export async function disconnectFacebookChannel(channelId: string): Promise<void> {
  await request<void>(
    `/api/v1/facebook/channels/${encodeURIComponent(channelId)}?workspace_id=${encodeURIComponent(DEMO_WORKSPACE_ID)}`,
    { method: 'DELETE' }
  )
}

export async function createFacebookLiveSession(input: {
  channel_ids: string[]
  source_url: string
  title: string
  description: string
}): Promise<FacebookLiveSession> {
  return request<FacebookLiveSession>('/api/v1/facebook/live-sessions', {
    method: 'POST',
    body: JSON.stringify({
      workspace_id: DEMO_WORKSPACE_ID,
      ...input,
    }),
  })
}

export async function stopFacebookLiveSession(
  sessionId: string
): Promise<FacebookLiveSession> {
  return request<FacebookLiveSession>(
    `/api/v1/facebook/live-sessions/${encodeURIComponent(sessionId)}/stop`,
    { method: 'POST' }
  )
}
