'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import type { PDFDocumentProxy, RenderTask } from 'pdfjs-dist';
import type { Page } from './review';

import { makeSession, MAX_GLYPHS, MAX_GROUPS, MAX_TEXT, MAX_SESSION_BYTES, restoreSession, withEvent, type Action, type Evidence, type Group } from './session';

export default function EvidenceWorkspace({ file, pdf, pages, current, move, lang, documentId, onDirty, isActive }: { file: File; pdf: PDFDocumentProxy; pages: Page[]; current: number; move: (n: number) => void; lang: 'en' | 'fa'; documentId: string; onDirty: (dirty: boolean) => void; isActive: boolean }) {
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [error, setError] = useState('');
  const [sessionError, setSessionError] = useState('');
  const [sessionMessage, setSessionMessage] = useState<'' | 'downloaded' | 'restored'>('');
  const [importing, setImporting] = useState(false);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const [selected, setSelected] = useState<string[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const fa = lang === 'fa';
  const decisionLabel = (value: Group['decision']) => fa ? ({ unreviewed: 'بررسی‌نشده', approved: 'تأییدشده', rejected: 'ردشده' })[value] : value;
  const actionLabel = (value: Action) => fa ? ({ proposed: 'پیشنهاد', edited: 'ویرایش', linked_header: 'پیوند عنوان', asserted: 'بررسی انسانی', accepted: 'پذیرش', rejected: 'رد', restored: 'بازیابی', imported_snapshot: 'تصویر واردشده' })[value] : value;
  const group = groups.find(g => g.id === active);
  const sessionContents = useMemo(() => JSON.stringify(makeSession(documentId, pages.length, groups), null, 2), [documentId, pages.length, groups]);
  const sessionBytes = useMemo(() => new Blob([sessionContents]).size, [sessionContents]);
  useEffect(() => {
    let cancelled = false;
    setEvidence(null); setSelected([]); setError(''); setActive(null);
    fetch(`http://127.0.0.1:${process.env.NEXT_PUBLIC_API_PORT || '8000'}/api/evidence/${current + 1}`, { method: 'POST', headers: { 'Content-Type': 'application/pdf' }, body: file })
      .then(async r => { const data = await r.json(); if (!r.ok) throw new Error(data.error); if (!cancelled) setEvidence(data); })
      .catch(e => { if (!cancelled) setError(e.message); });
    return () => { cancelled = true; };
  }, [file, current]);
  useEffect(() => {
    let cancelled = false; let task: RenderTask | undefined;
    (async () => { const p = await pdf.getPage(current + 1); if (cancelled || !canvas.current) return; const viewport = p.getViewport({ scale: 1.5 }); const ctx = canvas.current.getContext('2d'); if (!ctx) return; canvas.current.width = viewport.width; canvas.current.height = viewport.height; task = p.render({ canvasContext: ctx, viewport }); try { await task.promise; } catch { /* cancelled on page switch */ } })();
    return () => { cancelled = true; task?.cancel(); };
  }, [pdf, current]);
  const chosen = evidence?.glyphs.filter(g => selected.includes(g.id)) ?? [];
  const selectionTooLarge = chosen.length > MAX_GLYPHS || chosen.map(g => g.text).join('').length > MAX_TEXT;
  function update(change: Partial<Group>, action: Action) { if (group) { onDirty(true); setGroups(gs => gs.map(g => g.id === group.id ? withEvent({ ...g, ...change }, action) : g)); } }
  function propose() {
    if (!chosen.length || selectionTooLarge || groups.length >= MAX_GROUPS) return;
    const g: Group = { id: crypto.randomUUID(), page: current + 1, glyphs: chosen, original: chosen.map(x => x.text).join(''), value: chosen.map(x => x.text).join(''), header: [], assertions: false, decision: 'unreviewed', history: [], imported: false };
    onDirty(true); setGroups(gs => [...gs, withEvent(g, 'proposed')]); setActive(g.id); setSelected([]);
  }
  function download() {
    const approved = groups.filter(g => g.decision === 'approved' && g.assertions && g.header.length > 0 && g.value.trim()).map(({ id, page, glyphs, original, value, header, assertions, decision }) => ({ id, page, glyphs, original, value, header, assertions, decision }));
    const url = URL.createObjectURL(new Blob([JSON.stringify({ document_id: documentId, groups: approved }, null, 2)], { type: 'application/json' }));
    const a = document.createElement('a'); a.href = url; a.download = 'evidence-reviewed.json'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  function downloadSession() {
    if (sessionBytes > MAX_SESSION_BYTES) { setSessionError(fa ? 'نشست بیش از حد بزرگ است (حداکثر ۲ مگابایت).' : 'Session exceeds the 2 MiB limit.'); return; }
    const url = URL.createObjectURL(new Blob([sessionContents], { type: 'application/json' }));
    const a = document.createElement('a'); a.href = url; a.download = 'evidence-review-session.json'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
    setSessionError(''); setSessionMessage('downloaded');
  }
  function removeGroup() {
    if (!group || !window.confirm(fa ? 'این گروه و تاریخچه آن حذف شود؟ این کار قابل بازگشت نیست.' : 'Remove this group and its review history? This cannot be undone.')) return;
    setGroups(previous => previous.filter(item => item.id !== group.id)); setActive(null); onDirty(true);
  }
  async function resume(sessionFile: File) {
    setSessionError(''); setSessionMessage(''); setImporting(true);
    try {
      if (sessionFile.size > MAX_SESSION_BYTES) throw new Error('Session exceeds the 2 MiB limit');
      const raw: unknown = JSON.parse(await sessionFile.text());
      const restored = await restoreSession(raw, documentId, pages.length, async page => {
        const response = await fetch(`http://127.0.0.1:${process.env.NEXT_PUBLIC_API_PORT || '8000'}/api/evidence/${page}`, { method: 'POST', headers: { 'Content-Type': 'application/pdf' }, body: file });
        const data = await response.json();
        if (!response.ok) throw new Error('A referenced page is unsupported or could not be extracted');
        return data as Evidence;
      });
      if (!alive.current) return;
      if (!window.confirm(fa ? 'نشست فعلی با نشست واردشده جایگزین شود؟ تأییدهای قبلی نیاز به بررسی دوباره دارند.' : 'Replace the current evidence review with this session? Imported approvals require a fresh human review.')) return;
      setGroups(restored); setActive(null); setSelected([]); onDirty(true);
      setSessionMessage('restored');
    } catch (e) {
      if (alive.current) setSessionError(`${fa ? 'بازیابی نشست ناموفق بود' : 'Could not resume session'}: ${e instanceof Error ? e.message : 'Invalid session'}`);
    } finally { if (alive.current) setImporting(false); }
  }
  return <section aria-label={fa ? 'بررسی شواهد' : 'Evidence review'}>
    <div className="mb-4 rounded-lg bg-amber-50 p-4 text-amber-950"><strong>{fa ? 'آزمایشی · بررسی انسانی لازم است' : 'Experimental · Human review required'}</strong><p>{fa ? 'گروه‌بندی و ارتباط عنوان خودکار نیست. تأیید، گواهی ماشینی صحت نیست.' : 'Grouping and header links are never inferred. Approval is a human decision, not a machine certification.'}</p></div>
    <div className="mb-4 flex flex-wrap gap-2"><button className="rounded border p-2" onClick={() => move(-1)} disabled={current === 0}>{fa ? 'صفحه قبل' : 'Previous page'}</button><span className="p-2" dir="ltr">{current + 1} / {pages.length}</span><button className="rounded border p-2" onClick={() => move(1)} disabled={current === pages.length - 1}>{fa ? 'صفحه بعد' : 'Next page'}</button><button className="rounded border p-2" onClick={download}>{fa ? 'دریافت شواهد تأییدشده' : 'Download approved evidence'}</button><button className="rounded border p-2" onClick={downloadSession}>{fa ? 'دریافت نشست بررسی' : 'Download Review Session'}</button>{isActive && <label className="cursor-pointer rounded border p-2 focus-within:outline-2 focus-within:outline-blue-700">{fa ? 'بازیابی نشست بررسی (JSON)' : 'Resume Review Session (JSON)'}<input className="sr-only" type="file" accept="application/json,.json" disabled={importing} onChange={e => { const f = e.target.files?.[0]; if (f) void resume(f); e.target.value = ''; }} /></label>}</div>
    <p className={sessionBytes >= MAX_SESSION_BYTES * 0.8 ? 'mb-3 text-sm font-bold text-amber-900' : 'mb-3 text-sm text-slate-600'}>{fa ? 'حجم نشست' : 'Session size'}: {(sessionBytes / 1024 / 1024).toFixed(2)} / 2 MiB {sessionBytes >= MAX_SESSION_BYTES * 0.8 && (sessionBytes > MAX_SESSION_BYTES ? (fa ? '· بیش از محدودیت؛ برای دریافت نشست گروه‌ها را حذف کنید.' : '· Over the limit; remove groups before downloading.') : (fa ? '· نزدیک به محدودیت؛ برای کاهش حجم گروه‌ها را حذف کنید.' : '· Near the limit; remove groups to reduce its size.'))}</p>
    {sessionError && <p role="alert" className="mb-4 rounded bg-red-50 p-3 text-red-900">{sessionError}</p>}
    <p className="mb-3 text-sm" aria-live="polite">{importing ? (fa ? 'در حال بررسی نشست…' : 'Validating session…') : sessionMessage === 'restored' ? (fa ? 'نشست بازیابی شد. بررسی‌های واردشده احراز هویت نشده‌اند؛ تأییدها باید دوباره بررسی شوند.' : 'Session restored. Imported reviews are not independently authenticated; approvals require re-confirmation.') : sessionMessage === 'downloaded' ? (fa ? 'دریافت فایل نشست آغاز شد. آن را در جای امن نگهداری کنید.' : 'Session download started. Store the file securely.') : ''}</p>
    {!evidence && !error && <p className="mb-3 text-sm" aria-live="polite">{fa ? 'در حال بارگذاری نویسه‌های صفحه…' : 'Loading page glyphs…'}</p>}
    {error && <p role="alert" className="mb-4 rounded bg-red-50 p-3 text-red-900">{error}</p>}
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1.7fr)_minmax(300px,0.8fr)]"><div className="overflow-auto bg-slate-200 p-4"><div className="relative mx-auto w-full max-w-[900px]" dir="ltr"><canvas ref={canvas} className="block h-auto w-full" aria-label={`Page ${current + 1}`} />{evidence?.glyphs.map(g => { const [x0,y0,x1,y1] = g.bbox; return <button key={g.id} aria-label={`Glyph ${g.text} ${g.provenance.object_index}`} aria-pressed={selected.includes(g.id)} title={`${g.text} (${g.bbox.map(n => n.toFixed(2)).join(', ')})`} onClick={() => setSelected(s => s.includes(g.id) ? s.filter(id => id !== g.id) : [...s, g.id])} className="absolute border border-transparent hover:border-blue-600 focus:border-blue-700 focus:outline-2 focus:outline-blue-700 aria-pressed:border-amber-700 aria-pressed:bg-amber-300/60" style={{left:`${100*x0/evidence.width}%`,top:`${100*y0/evidence.height}%`,width:`${100*(x1-x0)/evidence.width}%`,height:`${100*(y1-y0)/evidence.height}%`}} />; })}</div></div>
    <div className="rounded border bg-white p-4"><h2 className="font-bold">{fa ? 'شواهد انتخاب‌شده' : 'Selected evidence'}</h2><p className="text-sm">{fa ? 'برای انتخاب، نویسه‌ها را در صفحه فعال کنید.' : 'Select glyphs on the page. Order below follows the PDF source, not a reading order.'}</p>{!chosen.length && <p className="my-2 text-sm text-slate-500">{fa ? 'نویسه‌ای انتخاب نشده است.' : 'No glyphs selected.'}</p>}<ul className="max-h-40 overflow-auto text-sm" dir="ltr">{chosen.map(g => <li key={g.id}><bdi>{JSON.stringify(g.text)}</bdi> · <bdi dir="ltr">[{g.bbox.map(n => n.toFixed(2)).join(', ')}] pt · #{g.provenance.object_index}</bdi></li>)}</ul><button className="my-3 rounded border p-2" disabled={!chosen.length || selectionTooLarge || groups.length >= MAX_GROUPS} onClick={propose}>{fa ? 'پیشنهاد گروه' : 'Propose group'}</button>
    {(selectionTooLarge || groups.length >= MAX_GROUPS) && <p className="text-sm text-red-800">{fa ? 'حداکثر ۱۰۰۰ نویسه و ۱۰۰۰۰ حرف در هر انتخاب و ۵۰۰ گروه در هر نشست.' : 'Limit: 1,000 glyphs and 10,000 characters per selection; 500 groups per session.'}</p>}<h3 className="font-bold">{fa ? 'گروه‌های این صفحه' : 'Groups on this page'}</h3>{groups.filter(g => g.page === current + 1).map(g => <button key={g.id} className="m-1 rounded border p-2" onClick={() => setActive(g.id)}>{g.original} · {decisionLabel(g.decision)}</button>)}
    {group && <div className="mt-3 border-t pt-3">{group.imported && <p className="mb-2 rounded bg-amber-50 p-2 text-sm">{fa ? 'بررسی واردشده مستقلاً احراز هویت نشده است. تأیید پیشین نیاز به بازبینی و تأیید دوباره دارد.' : 'Imported review is not independently authenticated. Prior approval requires fresh review and re-confirmation.'}</p>}<p>{fa ? 'متن اصلی' : 'Original'}: <b dir="auto">{group.original}</b></p><p className="text-xs break-all">{group.glyphs.map(g => g.id).join(', ')}</p><label className="my-2 block">{fa ? 'مقدار بازبینی‌شده' : 'Reviewed value'}<input className="block w-full rounded border p-2" value={group.value} maxLength={10000} onChange={e => update({ value: e.target.value, decision: 'unreviewed' }, 'edited')} /></label><p>{fa ? 'عنوان فیزیکی' : 'Physical header'}: {group.header.length ? group.header.map(g => g.text).join('') : (fa ? 'نامشخص' : 'Unresolved')}</p><button className="my-2 rounded border p-2" disabled={!chosen.length || selectionTooLarge} onClick={() => { update({ header: chosen, assertions: false, decision: 'unreviewed' }, 'linked_header'); setSelected([]); }}>{fa ? 'پیوند نویسه‌های انتخاب‌شده به عنوان' : 'Link selected glyphs as physical header'}</button><label className="my-2 block"><input type="checkbox" checked={group.assertions} onChange={e => update({ assertions: e.target.checked, decision: 'unreviewed' }, 'asserted')} /> {fa ? 'خط، سلول، جهت، پیوستگی و ارتباط عنوان را مستقلاً بررسی کردم.' : 'I independently checked line, cell, direction, continuity and header association.'}</label><p>{fa ? 'وضعیت' : 'Status'}: <strong>{decisionLabel(group.decision)}</strong> · {group.assertions && group.header.length ? (fa ? 'آماده بررسی انسانی' : 'Human review ready') : (fa ? 'نامشخص · نیازمند بررسی' : 'Unresolved · review required')}</p><div className="flex gap-2"><button className="rounded border p-2" disabled={!group.assertions || !group.header.length || !group.value.trim()} onClick={() => update({ decision: 'approved' }, 'accepted')}>{fa ? 'پذیرش' : 'Accept'}</button><button className="rounded border p-2" onClick={() => update({ decision: 'rejected' }, 'rejected')}>{fa ? 'رد' : 'Reject'}</button><button className="rounded border border-red-700 p-2 text-red-800" onClick={removeGroup}>{fa ? 'حذف گروه' : 'Remove group'}</button></div><details className="mt-3 text-sm"><summary>{fa ? 'تاریخچه بررسی (حداکثر ۲۰۰ رویداد اخیر)' : 'Review history (latest 200 events)'}</summary><ol className="max-h-40 overflow-auto" dir="ltr">{group.history.map((h, i) => <li key={i}>{h.at} · {actionLabel(h.action)} · {decisionLabel(h.decision)} · <bdi>{h.value}</bdi></li>)}</ol></details></div>}</div></div>
  </section>;
}
