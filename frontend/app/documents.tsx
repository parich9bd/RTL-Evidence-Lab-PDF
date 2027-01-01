'use client';
import { useCallback, useEffect, useRef, useState } from 'react';
import { documentRequest, uploadDocument, type DocumentRecord } from './document-api';

export default function Documents({ fa, onClose, onResume, onExpired, onDeleted }: { fa: boolean; onClose: () => void; onResume: (doc: DocumentRecord) => Promise<void>; onExpired: () => void; onDeleted: (id: string) => void }) {
  const [docs, setDocs] = useState<DocumentRecord[]>([]);
  const [query, setQuery] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  const report = useCallback((e: unknown) => {
    if (!mounted.current) return;
    const message = e instanceof Error ? e.message : '';
    if (message === 'SESSION_EXPIRED') { onExpired(); return; }
    setError(message === 'DUPLICATE' ? (fa ? 'این سند قبلاً ذخیره شده است.' : 'This document is already saved.') : (fa ? 'عملیات ناموفق بود. دوباره تلاش کنید.' : `Unable to complete the operation. ${message}`));
  }, [fa, onExpired]);
  const load = useCallback(async () => { try { const r = await documentRequest(''); setDocs((await r.json()).documents); } catch (e) { report(e); } finally { setLoading(false); } }, [report]);
  useEffect(() => { void load(); }, [load]);
  async function run(fn: () => Promise<void>) { setBusy(true); setError(''); try { await fn(); } catch (e) { report(e); } finally { setBusy(false); } }
  return <section className="documents-page" aria-label={fa ? 'اسناد من' : 'My Documents'}><div className="documents-heading"><div><span className="micro-label">{fa ? 'فضای خصوصی محلی' : 'LOCAL PRIVATE WORKSPACE'}</span><h1>{fa ? 'اسناد من' : 'My Documents'}</h1><p>{fa ? 'فایل‌ها و نشست‌های ذخیره‌شده در این دستگاه.' : 'Files and review sessions saved on this device.'}</p></div><button className="button button-quiet" disabled={busy} onClick={onClose}>{fa ? 'بازگشت به فضای کار' : 'Back to workspace'}</button></div>
    <div className="documents-toolbar"><label>{fa ? 'جستجوی نام فایل' : 'Search filenames'}<input value={query} onChange={e => setQuery(e.target.value)} /></label><label className="button button-primary upload-control">{fa ? 'بارگذاری PDF' : 'Upload PDF'}<input className="sr-only" type="file" accept="application/pdf,.pdf" disabled={busy} onChange={e => { const file = e.target.files?.[0]; if (file) void run(async () => { await uploadDocument(file); await load(); }); e.target.value = ''; }} /></label></div>
    {error && <p role="alert" className="feedback feedback-error">{error}</p>}{loading ? <p role="status">{fa ? 'در حال بارگذاری…' : 'Loading documents…'}</p> : !docs.length ? <p className="documents-empty">{fa ? 'هنوز سندی ذخیره نشده است. برای شروع یک فایل PDF بارگذاری کنید.' : 'No saved documents yet. Upload a PDF to get started.'}</p> : !docs.filter(d => d.filename.toLocaleLowerCase().includes(query.toLocaleLowerCase())).length ? <p className="documents-empty">{fa ? 'سندی یافت نشد. عبارت دیگری را امتحان کنید.' : 'No matching documents. Try another search.'}</p> : <ul className="documents-list">{docs.filter(d => d.filename.toLocaleLowerCase().includes(query.toLocaleLowerCase())).map(doc => <li key={doc.id}><div><strong dir="auto">{doc.filename}</strong><p>{doc.page_count} {fa ? 'صفحه' : 'pages'} · {new Date(doc.updated_at).toLocaleDateString(fa ? 'fa-IR' : 'en-GB')}</p></div><div className="document-actions"><button disabled={busy} onClick={() => void run(() => onResume(doc))}>{fa ? 'ادامه' : 'Resume'}</button><button disabled={busy} onClick={() => void run(async () => { const blob = await (await documentRequest(`/${doc.id}/download`)).blob(); if (!mounted.current) return; const url = URL.createObjectURL(blob); const a = document.createElement('a'); a.href = url; a.download = doc.filename; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000); })}>{fa ? 'دریافت' : 'Download'}</button><button disabled={busy} onClick={() => { const name = window.prompt(fa ? 'نام جدید' : 'New filename', doc.filename); if (name !== null) void run(async () => { await documentRequest(`/${doc.id}`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ filename: name }) }); await load(); }); }}>{fa ? 'تغییر نام' : 'Rename'}</button><button disabled={busy} onClick={() => { if (window.confirm(fa ? 'این سند حذف شود؟' : 'Delete this document?')) void run(async () => { await documentRequest(`/${doc.id}`, { method: 'DELETE' }); onDeleted(doc.id); await load(); }); }}>{fa ? 'حذف' : 'Delete'}</button></div></li>)}</ul>}
  </section>;
}
