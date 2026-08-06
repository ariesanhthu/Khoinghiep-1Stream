import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, BookOpenCheck, Radio, ShieldCheck } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  CardFooter,
} from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { useAuthStore } from '@/store/authStore'

export function LoginPage() {
  const navigate = useNavigate()
  const login = useAuthStore((s) => s.login)
  const [account, setAccount] = useState('')
  const [password, setPassword] = useState('')

  const doLogin = (value: string) => {
    login(value)
    navigate('/live/preview')
  }

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    doLogin(account)
  }

  return (
    <main className="grid min-h-[100dvh] bg-background lg:grid-cols-[minmax(0,1.05fr)_minmax(420px,.95fr)]">
      <section className="relative hidden overflow-hidden bg-ink p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute inset-0 opacity-20 live-scanline" />
        <Link to="/" className="relative flex items-center gap-3">
          <img src="/images/1stream-mark.png" alt="" className="h-11 w-11 rounded-xl bg-white object-cover" />
          <div><span className="block font-extrabold tracking-[.1em]">1STREAM</span><span className="text-[10px] font-bold uppercase tracking-[.18em] text-amber-300">Education studio</span></div>
        </Link>
        <div className="relative max-w-xl">
          <p className="eyebrow text-amber-300">Từ dữ liệu đến phiên live</p>
          <h1 className="mt-5 text-5xl font-bold leading-[1.04] tracking-[-.045em]">Một phòng điều khiển rõ ràng cho đội ngũ tuyển sinh.</h1>
          <p className="mt-6 max-w-lg text-base leading-7 text-slate-300">Chuẩn bị nội dung, duyệt kịch bản và theo dõi phiên tư vấn trong cùng một workspace.</p>
          <div className="mt-10 grid grid-cols-3 gap-3">
            {[['Nội dung có duyệt', BookOpenCheck], ['Live đa nền tảng', Radio], ['Dữ liệu kiểm soát', ShieldCheck]].map(([label, Icon]) => {
              const ItemIcon = Icon as typeof BookOpenCheck
              return <div key={label as string} className="border-t border-white/20 pt-4"><ItemIcon className="h-5 w-5 text-amber-300" /><p className="mt-3 text-sm font-semibold text-slate-200">{label as string}</p></div>
            })}
          </div>
        </div>
        <p className="relative text-xs text-slate-500">1Stream · AI for education operations</p>
      </section>

      <section className="flex items-center justify-center px-4 py-10 sm:px-10">
      <div className="w-full max-w-md">
        <Link
          to="/"
          className="mb-8 inline-flex items-center gap-2 text-sm font-semibold text-muted-foreground hover:text-foreground lg:hidden"
        >
          <ArrowLeft className="h-4 w-4" />
          Quay lại trang chủ
        </Link>

        <Card className="border-0 bg-transparent shadow-none">
          <CardHeader className="px-0 text-left">
            <p className="eyebrow mb-2 text-primary">Workspace access</p>
            <CardTitle className="text-3xl font-bold tracking-[-.035em]">Đăng nhập vào Studio</CardTitle>
            <CardDescription>
              Đăng nhập demo — nhập bất kỳ giá trị nào.
            </CardDescription>
          </CardHeader>
          <CardContent className="px-0">
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="space-y-2">
                <Label htmlFor="account">Email hoặc tài khoản</Label>
                <Input
                  id="account"
                  placeholder="ban@1stream.ai"
                  value={account}
                  onChange={(e) => setAccount(e.target.value)}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="password">Mật khẩu</Label>
                <Input
                  id="password"
                  type="password"
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              <Button type="submit" variant="brand" className="w-full">
                Đăng nhập
              </Button>
            </form>

            <div className="my-6 flex items-center gap-3">
              <Separator className="flex-1" />
              <span className="text-[10px] font-bold uppercase tracking-[.16em] text-muted-foreground">Hoặc</span>
              <Separator className="flex-1" />
            </div>

            <div className="space-y-3">
              <Button
                variant="outline"
                className="w-full"
                onClick={() => doLogin('Google')}
              >
                Tiếp tục với Google
              </Button>
              <Button
                variant="outline"
                className="w-full"
                onClick={() => doLogin('Facebook')}
              >
                Tiếp tục với Facebook
              </Button>
            </div>
          </CardContent>
          <CardFooter className="justify-start px-0">
            <Link to="/" className="text-sm text-muted-foreground hover:text-primary">
              ← Quay lại trang chủ
            </Link>
          </CardFooter>
        </Card>
      </div>
      </section>
    </main>
  )
}
