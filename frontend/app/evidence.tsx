'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import type { PDFDocumentProxy, RenderTask } from 'pdfjs-dist';
import type { Page } from './review';
import { Icon } from './visuals';
import { documentRequest } from './document-api';

import { makeSession, MAX_GLYPHS, MAX_GROUPS, MAX_TEXT, MAX_SESSION_BYTES, restoreSession, withEvent, type Action, type Evidence, type Group } from './session';

export default function EvidenceWorkspace({ file, pdf, pages, current, move, lang, documentId, onDirty, isActive, initialGroups, savedId, onSaved, onExpired }: { file: File; pdf: PDFDocumentProxy; pages: Page[]; current: number; move: (n: number) => void; lang: 'en' | 'fa'; documentId: string; onDirty: (dirty: boolean) => void; isActive: boolean; initialGroups?: Group[]; savedId: string | null; onSaved: () => void; onExpired: () => void }) {
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [error, setError] = useState('');
  const [sessionError, setSessionError] = useState('');
  const [sessionMessage, setSessionMessage] = useState<'' | 'downloaded' | 'restored' | 'exported'>('');
  const [importing, setImporting] = useState(false);
  const [saving, setSaving] = useState(false);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  const [selected, setSelected] = useState<string[]>([]);
  const [groups, setGroups] = useState<Group[]>(initialGroups ?? []);
  const [active, setActive] = useState<string | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const fa = lang === 'fa';
  const decisionLabel = (value: Group['decision']) => fa ? ({ unreviewed: 'بررسی‌نشده', approved: 'تأییدشده', rejected: 'ردشده' })[value] : value;
  const actionLabel = (value: Action) => fa ? ({ proposed: 'پیشنهاد', edited: 'ویرایش', linked_header: 'پیوند عنوان', asserted: 'بررسی انسانی', accepted: 'پذیرش', rejected: 'رد', restored: 'بازیابی', imported_snapshot: 'تصویر واردشده' })[value] : value;
  const group = groups.find(g => g.id === active);
  const sessionContents = useMemo(() => JSON.stringify(makeSession(documentId, pages.length, groups), null, 2), [documentId, pages.length, groups]);
  const latestSession = useRef(sessionContents);
  useEffect(() => { latestSession.current = sessionContents; }, [sessionContents]);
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
    setSessionError(''); setSessionMessage('exported');
  }
  async function saveToAccount() {
    if (!savedId) return;
    setSessionError(''); setSaving(true);
    try {
      if (sessionBytes > MAX_SESSION_BYTES) throw new Error('Session exceeds 2 MiB');
      await documentRequest(`/${savedId}/session`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: sessionContents });
      if (alive.current && latestSession.current === sessionContents) onSaved();
    } catch (e) { if (!alive.current) return; if (e instanceof Error && e.message === 'SESSION_EXPIRED') onExpired(); setSessionError(fa ? 'ذخیره نشست ناموفق بود.' : 'Could not save review session. Your current review remains open.'); } finally { if (alive.current) setSaving(false); }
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
  const approvedCount = groups.filter(g => g.decision === 'approved' && g.assertions && g.header.length && g.value.trim()).length;
  const stage = group?.decision === 'approved' ? 4 : group?.header.length ? 3 : group ? 2 : 1;
  const steps = fa ? ['انتخاب مقدار', 'پیوند عنوان', 'بررسی', 'دریافت'] : ['Select value', 'Link header', 'Verify', 'Export'];
  return <section className="evidence-workspace" aria-label={fa ? 'بررسی شواهد' : 'Evidence review'}>
    <div className="evidence-heading"><div><div className="eyebrow"><span className="eyebrow-dot" /> {fa ? 'فضای آزمایشی' : 'EXPERIMENTAL WORKSPACE'}</div><h2>{fa ? 'بررسی شواهد' : 'Make evidence visible.'}</h2><p>{fa ? 'از نویسه تا تصمیم، همراه با منبع.' : 'From a single glyph to a decision, with the source in sight.'}</p></div><div className="review-required"><Icon name="eye" /><span>{fa ? 'بررسی انسانی لازم است' : 'Human review required'}</span></div></div>
    <div className="review-path" aria-label={fa ? 'مراحل بررسی' : 'Review steps'}>{steps.map((step, i) => <div key={step} className={`path-step ${stage === i + 1 ? 'current' : ''}`}><span className="step-number">{String(i + 1).padStart(2, '0')}</span><span>{step}</span>{i < steps.length - 1 && <span className="step-line" aria-hidden="true" />}</div>)}</div>
    <div className="evidence-notice"><Icon name="eye" /><p><strong>{fa ? 'آزمایشی · بررسی انسانی لازم است' : 'Experimental · Human review required'}</strong><br/>{fa ? 'گروه‌بندی و ارتباط عنوان خودکار نیست. تأیید، گواهی ماشینی صحت نیست.' : 'Grouping and header links are never inferred. Approval is a human decision, not a machine certification.'}</p></div>
    <div className="evidence-actions" id="session-actions"><div className="action-group">{savedId && <button className="button button-primary" disabled={saving} onClick={() => void saveToAccount()}>{fa ? 'ذخیره تغییرات' : 'Save changes'}</button>}<button className="button button-quiet" onClick={download}><Icon name="download" />{fa ? 'دریافت شواهد تأییدشده' : 'Download approved evidence'}</button><button className="button button-quiet" onClick={downloadSession}><Icon name="file" />{fa ? 'دریافت نشست بررسی' : 'Download Review Session'}</button>{isActive && <label className="button button-quiet upload-control"><Icon name="restore" />{fa ? 'بازیابی نشست بررسی (JSON)' : 'Resume Review Session (JSON)'}<input className="sr-only" type="file" accept="application/json,.json" disabled={importing} onChange={e => { const f = e.target.files?.[0]; if (f) void resume(f); e.target.value = ''; }} /></label>}</div><span className={sessionBytes >= MAX_SESSION_BYTES * 0.8 ? 'session-size size-warning' : 'session-size'}>{fa ? 'حجم نشست' : 'Session size'}: {(sessionBytes / 1024 / 1024).toFixed(2)} / 2 MiB {sessionBytes >= MAX_SESSION_BYTES * 0.8 && (sessionBytes > MAX_SESSION_BYTES ? (fa ? '· بیش از محدودیت؛ برای دریافت نشست گروه‌ها را حذف کنید.' : '· Over the limit; remove groups before downloading.') : (fa ? '· نزدیک به محدودیت؛ برای کاهش حجم گروه‌ها را حذف کنید.' : '· Near the limit; remove groups to reduce its size.'))}</span></div>
    {sessionError && <p role="alert" className="feedback feedback-error">{sessionError}</p>}
    <p className={sessionMessage || importing ? 'feedback feedback-success' : 'sr-only'} aria-live="polite">{importing ? (fa ? 'در حال بررسی نشست…' : 'Validating session…') : sessionMessage === 'restored' ? (fa ? 'نشست بازیابی شد. بررسی‌های واردشده احراز هویت نشده‌اند؛ تأییدها باید دوباره بررسی شوند.' : 'Session restored. Imported reviews are not independently authenticated; approvals require re-confirmation.') : sessionMessage === 'downloaded' ? (fa ? 'دریافت فایل نشست آغاز شد. آن را در جای امن نگهداری کنید.' : 'Session download started. Store the file securely.') : sessionMessage === 'exported' ? (fa ? 'دریافت شواهد تأییدشده آغاز شد.' : 'Approved evidence download started.') : ''}</p>
    {!evidence && !error && <p className="feedback" aria-live="polite">{fa ? 'در حال بارگذاری نویسه‌های صفحه…' : 'Loading page glyphs…'}</p>}
    {error && <p role="alert" className="feedback feedback-error">{error}</p>}
    <div className="evidence-grid">
      <div className="source-panel"><div className="source-toolbar"><div><span className="micro-label">{fa ? 'سند اصلی' : 'SOURCE DOCUMENT'}</span><p>{fa ? 'برای انتخاب روی نویسه‌ها بزنید' : 'Select glyphs directly on the page'}</p></div><nav className="page-navigation" aria-label={fa ? 'صفحه' : 'Page'}><button disabled={current === 0} onClick={() => move(-1)} aria-label={fa ? 'صفحه قبل' : 'Previous page'}>‹</button><span dir="ltr">{current + 1} <span>/</span> {pages.length}</span><button disabled={current === pages.length - 1} onClick={() => move(1)} aria-label={fa ? 'صفحه بعد' : 'Next page'}>›</button></nav></div>
        <div className="pdf-stage"><div className="pdf-sheet" dir="ltr"><canvas ref={canvas} className="block h-auto w-full" aria-label={`Page ${current + 1}`} />{evidence?.glyphs.map(g => { const [x0,y0,x1,y1] = g.bbox; return <button key={g.id} aria-label={`Glyph ${g.text} ${g.provenance.object_index}`} aria-pressed={selected.includes(g.id)} title={`${g.text} (${g.bbox.map(n => n.toFixed(2)).join(', ')})`} onClick={() => setSelected(s => s.includes(g.id) ? s.filter(id => id !== g.id) : [...s, g.id])} className="glyph-overlay" style={{left:`${100*x0/evidence.width}%`,top:`${100*y0/evidence.height}%`,width:`${100*(x1-x0)/evidence.width}%`,height:`${100*(y1-y0)/evidence.height}%`}} />; })}</div></div>
        <div className="source-foot"><span><span className="small-dot" /> {fa ? 'منبع محلی · بدون بارگذاری خارجی' : 'LOCAL SOURCE · NO EXTERNAL UPLOAD'}</span><span dir="ltr">SHA-256 {documentId.slice(0, 12)}…</span></div>
      </div>
      <aside className="inspector"><div className="inspector-head"><div><span className="micro-label">{fa ? 'بررسی جزئیات' : 'EVIDENCE INSPECTOR'}</span><h3>{fa ? 'شواهد انتخاب‌شده' : 'Selected evidence'}</h3></div><span className="count-pill">{chosen.length}</span></div><p className="inspector-intro">{fa ? 'برای انتخاب، نویسه‌ها را در صفحه فعال کنید.' : 'Select glyphs on the page. Order below follows the PDF source, not a reading order.'}</p>
        {!chosen.length ? <div className="empty-selection"><span className="empty-icon"><Icon name="eye" /></span><p>{fa ? 'نویسه‌ای انتخاب نشده است.' : 'No glyphs selected.'}</p><small>{fa ? 'یک نویسه را از صفحه انتخاب کنید.' : 'Choose a glyph to begin.'}</small></div> : <ul className="glyph-list" dir="ltr">{chosen.map(g => <li key={g.id}><bdi className="glyph-character">{JSON.stringify(g.text)}</bdi><bdi dir="ltr">[{g.bbox.map(n => n.toFixed(2)).join(', ')}] pt · #{g.provenance.object_index}</bdi></li>)}</ul>}
        <button className="button button-primary full-button" disabled={!chosen.length || selectionTooLarge || groups.length >= MAX_GROUPS} onClick={propose}><Icon name="link" />{fa ? 'پیشنهاد گروه' : 'Propose group'}</button>
        {(selectionTooLarge || groups.length >= MAX_GROUPS) && <p className="inline-error">{fa ? 'حداکثر ۱۰۰۰ نویسه و ۱۰۰۰۰ حرف در هر انتخاب و ۵۰۰ گروه در هر نشست.' : 'Limit: 1,000 glyphs and 10,000 characters per selection; 500 groups per session.'}</p>}
        <div className="group-section"><div className="section-title"><h3>{fa ? 'گروه‌های این صفحه' : 'Groups on this page'}</h3><span>{groups.filter(g => g.page === current + 1).length}</span></div>{groups.filter(g => g.page === current + 1).length === 0 && <p className="subtle-empty">{fa ? 'هنوز گروهی پیشنهاد نشده است.' : 'No groups proposed yet.'}</p>}<div className="group-list">{groups.filter(g => g.page === current + 1).map(g => <button key={g.id} className={`group-card ${active === g.id ? 'selected' : ''}`} onClick={() => setActive(g.id)}><span dir="auto">{g.original}</span><span className={`decision-badge ${g.decision}`}>{decisionLabel(g.decision)}</span></button>)}</div></div>
        {group && <div className="review-card"><div className="review-title"><div><span className="micro-label">{fa ? 'تصمیم انسانی' : 'HUMAN DECISION'}</span><h3>{fa ? 'بررسی گروه' : 'Review group'}</h3></div><span className={`decision-badge ${group.decision}`}>{decisionLabel(group.decision)}</span></div>
          {group.imported && <p className="import-notice">{fa ? 'بررسی واردشده مستقلاً احراز هویت نشده است. تأیید پیشین نیاز به بازبینی و تأیید دوباره دارد.' : 'Imported review is not independently authenticated. Prior approval requires fresh review and re-confirmation.'}</p>}
          <div className="original-field"><span>{fa ? 'متن اصلی' : 'Original'}:</span> <b dir="auto">{group.original}</b></div><details className="provenance"><summary>{fa ? 'شناسه‌های شواهد و منبع' : 'Source evidence & provenance'}</summary><p dir="ltr">{group.glyphs.map(g => g.id).join(', ')}</p></details>
          <label className="field-label">{fa ? 'مقدار بازبینی‌شده' : 'Reviewed value'}<input dir="auto" value={group.value} maxLength={10000} onChange={e => update({ value: e.target.value, decision: 'unreviewed' }, 'edited')} /></label>
          <div className="header-field" key={group.header.map(g => g.id).join('|')}><span>{fa ? 'عنوان فیزیکی' : 'Physical header'}:</span> <b dir="auto">{group.header.length ? group.header.map(g => g.text).join('') : (fa ? 'نامشخص' : 'Unresolved')}</b></div><button className="button button-link full-button" disabled={!chosen.length || selectionTooLarge} onClick={() => { update({ header: chosen, assertions: false, decision: 'unreviewed' }, 'linked_header'); setSelected([]); }}><Icon name="link" />{fa ? 'پیوند نویسه‌های انتخاب‌شده به عنوان' : 'Link selected glyphs as physical header'}</button>
          <label className="verification-check"><input type="checkbox" checked={group.assertions} onChange={e => update({ assertions: e.target.checked, decision: 'unreviewed' }, 'asserted')} /><span>{fa ? 'خط، سلول، جهت، پیوستگی و ارتباط عنوان را مستقلاً بررسی کردم.' : 'I independently checked line, cell, direction, continuity and header association.'}</span></label>
          <p className="decision-line">{fa ? 'وضعیت' : 'Status'}: <strong>{decisionLabel(group.decision)}</strong> · <span>{group.assertions && group.header.length ? (fa ? 'آماده بررسی انسانی' : 'Human review ready') : (fa ? 'نامشخص · نیازمند بررسی' : 'Unresolved · review required')}</span></p>
          <div className="decision-actions"><button className="button button-approve" disabled={!group.assertions || !group.header.length || !group.value.trim()} onClick={() => update({ decision: 'approved' }, 'accepted')}><Icon name="check" />{fa ? 'پذیرش' : 'Accept'}</button><button className="button button-quiet" onClick={() => update({ decision: 'rejected' }, 'rejected')}>{fa ? 'رد' : 'Reject'}</button><button className="button button-remove" onClick={removeGroup}>{fa ? 'حذف گروه' : 'Remove group'}</button></div>
          <details className="history"><summary>{fa ? 'تاریخچه بررسی (حداکثر ۲۰۰ رویداد اخیر)' : 'Review history (latest 200 events)'}</summary><ol dir="ltr">{group.history.map((h, i) => <li key={i}>{h.at} · {actionLabel(h.action)} · {decisionLabel(h.decision)} · <bdi>{h.value}</bdi></li>)}</ol></details>
        </div>}
      </aside>
    </div><div className="evidence-footer"><span>{fa ? 'تأیید فقط با تصمیم انسان' : 'APPROVAL IS A HUMAN DECISION'}</span><span>{fa ? `گروه‌های تأییدشده: ${approvedCount}` : `${approvedCount} approved ${approvedCount === 1 ? 'group' : 'groups'}`}</span></div>
  </section>;
}
