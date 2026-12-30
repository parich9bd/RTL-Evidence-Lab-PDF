'use client';

import { useEffect, useState } from 'react';

const api = () => `http://${window.location.hostname === 'localhost' ? 'localhost' : '127.0.0.1'}:${process.env.NEXT_PUBLIC_API_PORT || '8000'}`;

export default function Account({ fa }: { fa: boolean }) {
  const [email, setEmail] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
  const [signup, setSignup] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [available, setAvailable] = useState(false);
  const unavailable = fa ? 'اتصال به سرویس ممکن نیست. دستور اجرای محلی را اجرا کنید.' : 'API unreachable. Start both services with ./scripts/dev.sh.';
  useEffect(() => {
    fetch(`${api()}/api/account/status`, { credentials: 'include' }).then(r => { if (!r.ok) throw new Error(); return r.json(); }).then(data => { setEmail(data.email); setAvailable(true); }).catch(() => setError(unavailable));
  }, [unavailable]);
  async function submit(action: string, values: object = {}) {
    setBusy(true); setError('');
    try {
      const response = await fetch(`${api()}/api/account/${action}`, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values) });
      if (!response.ok) { setError(response.status === 429 ? (fa ? 'تلاش بیش از حد؛ ۱۵ دقیقه بعد دوباره امتحان کنید.' : 'Too many attempts. Try again in 15 minutes.') : (fa ? 'احراز هویت ممکن نشد. اطلاعات را بررسی کنید.' : 'Unable to authenticate. Check your details.')); return; }
      const data = await response.json(); setEmail(data.email || null); setAvailable(true); setOpen(false); setSignup(false);
    } catch { setError(unavailable); }
    finally { setBusy(false); }
  }
  return <div className="account-control">
    {email ? <><span dir="ltr">{email}</span> <span>{fa ? 'رایگان' : 'Free'}</span> <button disabled={busy} onClick={() => void submit('logout')}>{fa ? 'خروج' : 'Log out'}</button></> : <button onClick={() => setOpen(!open)}>{fa ? 'حساب / ورود' : 'Account / Log in'}</button>}
    {(!available || error) && <span role="alert" className="account-error">{error}</span>}
    {open && !email && <div className="account-popover"><h2>{signup ? (fa ? 'ساخت حساب رایگان' : 'Create free account') : (fa ? 'ورود' : 'Log in')}</h2><form onSubmit={event => { event.preventDefault(); const data = new FormData(event.currentTarget); void submit(signup ? 'signup' : 'login', { email: data.get('email'), password: data.get('password') }); }}><label>{fa ? 'ایمیل' : 'Email'}<input name="email" type="email" autoComplete="email" required maxLength={254} dir="ltr" /></label><label>{fa ? 'گذرواژه (حداقل ۱۲ نویسه)' : 'Password (at least 12 characters)'}<input name="password" type="password" autoComplete={signup ? 'new-password' : 'current-password'} required minLength={12} maxLength={128} dir="ltr" /></label><button className="button button-primary" disabled={busy}>{signup ? (fa ? 'ثبت‌نام' : 'Sign up') : (fa ? 'ورود' : 'Log in')}</button></form><button onClick={() => { setSignup(!signup); setError(''); }}>{signup ? (fa ? 'حساب دارید؟ ورود' : 'Already have an account? Log in') : (fa ? 'ساخت حساب رایگان' : 'Create a free account')}</button><button onClick={() => setOpen(false)}>{fa ? 'بستن' : 'Close'}</button></div>}
  </div>;
}
