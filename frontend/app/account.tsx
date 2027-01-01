'use client';
import { useEffect, useRef, useState } from 'react';
import { api } from './document-api';

export default function Account({ fa, email, onAccount, onDocuments, canLogout }: { fa: boolean; email: string | null; onAccount: (email: string | null) => void; onDocuments: () => void; canLogout: () => boolean }) {
  const [open, setOpen] = useState(false);
  const [signup, setSignup] = useState(false);
  const [error, setError] = useState('');
  const [unreachable, setUnreachable] = useState(false);
  const [busy, setBusy] = useState(false);
  const [visible, setVisible] = useState(false);
  const generation = useRef(0);
  const trigger = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const current = generation.current;
    fetch(`${api()}/api/account/status`, { credentials: 'include', cache: 'no-store' }).then(r => { if (!r.ok) throw new Error(); return r.json(); }).then(data => { if (generation.current === current) onAccount(data.email); }).catch(() => { if (generation.current === current) setUnreachable(true); });
    const counter = generation;
    return () => { counter.current++; };
  }, [onAccount]);
  useEffect(() => {
    if (!open) return;
    const dismiss = (event: PointerEvent) => { if (!panel.current?.contains(event.target as Node) && !trigger.current?.contains(event.target as Node)) setOpen(false); };
    document.addEventListener('pointerdown', dismiss);
    return () => document.removeEventListener('pointerdown', dismiss);
  }, [open]);
  async function submit(action: string, values: object = {}) {
    generation.current++; setBusy(true); setError(''); setUnreachable(false);
    try {
      const response = await fetch(`${api()}/api/account/${action}`, { method: 'POST', credentials: 'include', cache: 'no-store', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(values) });
      if (!response.ok) { setError(response.status === 429 ? (fa ? 'تلاش بیش از حد؛ ۱۵ دقیقه بعد دوباره امتحان کنید.' : 'Too many attempts. Try again in 15 minutes.') : (fa ? 'احراز هویت ممکن نشد. اطلاعات خود را بررسی کنید.' : 'Unable to authenticate. Check your details.')); return; }
      const data = await response.json(); onAccount(data.email || null); setOpen(false); setSignup(false); setVisible(false); trigger.current?.focus();
    } catch { setUnreachable(true); } finally { setBusy(false); }
  }
  const close = () => { setOpen(false); trigger.current?.focus(); };
  return <div className="account-control" onKeyDown={event => { if (event.key === 'Escape' && open) { event.stopPropagation(); close(); } }}>
    <button ref={trigger} className="account-trigger" aria-expanded={open} aria-controls="account-panel" onClick={() => setOpen(!open)}><svg aria-hidden="true" className="account-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="8" r="3.5" /><path d="M5 20v-1a7 7 0 0 1 14 0v1" /></svg>{email ? (fa ? 'حساب' : 'Account') : (fa ? 'حساب / ورود' : 'Account / Log in')}</button>
    {open && <div ref={panel} id="account-panel" className="account-popover" aria-label={fa ? 'حساب کاربری' : 'Account'}>
      <div className="account-panel-heading"><div><span className="micro-label">{fa ? 'فضای خصوصی محلی' : 'LOCAL WORKSPACE'}</span><h2>{email ? (fa ? 'حساب کاربری' : 'Your account') : signup ? (fa ? 'ساخت حساب' : 'Create account') : (fa ? 'ورود' : 'Log in')}</h2></div><button className="account-close" aria-label={fa ? 'بستن' : 'Close'} onClick={close}>×</button></div>
      {email ? <><p className="account-caption">{fa ? 'وارد شده با' : 'Signed in as'}</p><p className="account-email" dir="ltr">{email}</p><div className="account-menu"><button onClick={() => { setOpen(false); onDocuments(); }}>{fa ? 'اسناد من' : 'My Documents'} <span aria-hidden="true">↗</span></button><button disabled={busy} onClick={() => { if (canLogout()) void submit('logout'); }}>{busy ? (fa ? 'در حال خروج…' : 'Logging out…') : (fa ? 'خروج' : 'Log out')}</button></div></> : <><p className="account-intro">{signup ? (fa ? 'برای ذخیره اسناد و نشست‌های بررسی در این دستگاه حساب بسازید.' : 'Create a local account to save documents and review sessions on this device.') : (fa ? 'برای دسترسی به اسناد و نشست‌های ذخیره‌شده وارد شوید.' : 'Access your saved documents and review sessions.')}</p><form onSubmit={event => { event.preventDefault(); const data = new FormData(event.currentTarget); void submit(signup ? 'signup' : 'login', { email: data.get('email'), password: data.get('password') }); }}><label>{fa ? 'ایمیل' : 'Email'}<input name="email" type="email" autoComplete="email" required maxLength={254} dir="ltr" /></label><label>{fa ? 'گذرواژه' : 'Password'}<span className="password-field"><input name="password" type={visible ? 'text' : 'password'} autoComplete={signup ? 'new-password' : 'current-password'} required minLength={12} maxLength={128} dir="ltr" aria-describedby="password-hint" /><button type="button" className="password-toggle" aria-pressed={visible} onClick={() => setVisible(!visible)}>{visible ? (fa ? 'پنهان' : 'Hide') : (fa ? 'نمایش' : 'Show')}</button></span><span id="password-hint" className="field-hint">{fa ? 'حداقل ۱۲ نویسه' : 'At least 12 characters'}</span></label>{(error || unreachable) && <p role="alert" className="account-error">{unreachable ? (fa ? 'اتصال به سرویس ممکن نیست.' : 'API unreachable. Start both services with ./scripts/dev.sh.') : error}</p>}<button className="button button-primary account-submit" disabled={busy}>{busy ? (fa ? 'لطفاً صبر کنید…' : 'Please wait…') : signup ? (fa ? 'ثبت‌نام' : 'Sign up') : (fa ? 'ورود' : 'Log in')}</button></form><div className="account-switch"><button onClick={() => { setSignup(!signup); setError(''); setVisible(false); }}>{signup ? (fa ? 'حساب دارید؟ ورود' : 'Already have an account? Log in') : (fa ? 'ساخت حساب' : 'Create account')}</button></div></>}
      {email && (error || unreachable) && <p role="alert" className="account-error">{unreachable ? (fa ? 'اتصال به سرویس ممکن نیست.' : 'API unreachable. Start both services with ./scripts/dev.sh.') : error}</p>}
    </div>}
    {!open && unreachable && <span role="alert" className="sr-only">{fa ? 'اتصال به سرویس ممکن نیست.' : 'API unreachable.'}</span>}
  </div>;
}
