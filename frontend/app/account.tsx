'use client';
import { useEffect, useRef, useState } from 'react';
import { api } from './document-api';

export default function Account({ fa, email, onAccount, onDocuments, canLogout }: { fa: boolean; email: string | null; onAccount: (email: string | null) => void; onDocuments: () => void; canLogout: () => boolean }) {
  const [open, setOpen] = useState(false);
  const [signup, setSignup] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const generation = useRef(0);
  const unavailable = fa ? 'اتصال به سرویس ممکن نیست.' : 'API unreachable. Start both services with ./scripts/dev.sh.';
  useEffect(() => {
    const current = generation.current;
    fetch(`${api()}/api/account/status`, { credentials: 'include', cache: 'no-store' }).then(r => { if (!r.ok) throw new Error(); return r.json(); }).then(data => { if (generation.current === current) onAccount(data.email); }).catch(() => { if (generation.current === current) setError('API unreachable. Start both services with ./scripts/dev.sh.'); });
    const counter = generation;
    return () => { counter.current++; };
  }, [onAccount]);
  async function submit(action: string, values: object = {}) {
    generation.current++; setBusy(true); setError('');
    try {
      const response = await fetch(`${api()}/api/account/${action}`, { method: 'POST', credentials: 'include', cache: 'no-store', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values) });
      if (!response.ok) { setError(response.status === 429 ? (fa ? 'تلاش بیش از حد؛ ۱۵ دقیقه بعد دوباره امتحان کنید.' : 'Too many attempts. Try again in 15 minutes.') : (fa ? 'احراز هویت ممکن نشد.' : 'Unable to authenticate. Check your details.')); return; }
      const data = await response.json(); onAccount(data.email || null); setOpen(false); setSignup(false);
    } catch { setError(unavailable); } finally { setBusy(false); }
  }
  return <div className="account-control" onKeyDown={event => { if (event.key === 'Escape') { setOpen(false); (event.currentTarget.querySelector('button') as HTMLButtonElement | null)?.focus(); } }}>
    <button aria-expanded={open} aria-haspopup="true" onClick={() => setOpen(!open)}>{email ? (fa ? 'حساب' : 'Account') : (fa ? 'حساب / ورود' : 'Account / Log in')}</button>
    {error && <span role="alert" className="account-error">{error}</span>}
    {open && <div className="account-popover">{email ? <><p dir="ltr">{email}</p><button onClick={() => { setOpen(false); onDocuments(); }}>{fa ? 'اسناد من' : 'My Documents'}</button><button disabled={busy} onClick={() => { if (canLogout()) void submit('logout'); }}>{fa ? 'خروج' : 'Log out'}</button></> : <><h2>{signup ? (fa ? 'ساخت حساب' : 'Create account') : (fa ? 'ورود' : 'Log in')}</h2><form onSubmit={event => { event.preventDefault(); const data = new FormData(event.currentTarget); void submit(signup ? 'signup' : 'login', { email: data.get('email'), password: data.get('password') }); }}><label>{fa ? 'ایمیل' : 'Email'}<input name="email" type="email" autoComplete="email" required maxLength={254} dir="ltr" /></label><label>{fa ? 'گذرواژه (حداقل ۱۲ نویسه)' : 'Password (at least 12 characters)'}<input name="password" type="password" autoComplete={signup ? 'new-password' : 'current-password'} required minLength={12} maxLength={128} dir="ltr" /></label><button className="button button-primary" disabled={busy}>{signup ? (fa ? 'ثبت‌نام' : 'Sign up') : (fa ? 'ورود' : 'Log in')}</button></form><button onClick={() => { setSignup(!signup); setError(''); }}>{signup ? (fa ? 'حساب دارید؟ ورود' : 'Already have an account? Log in') : (fa ? 'ساخت حساب' : 'Create account')}</button></>}<button onClick={() => setOpen(false)}>{fa ? 'بستن' : 'Close'}</button></div>}
  </div>;
}
