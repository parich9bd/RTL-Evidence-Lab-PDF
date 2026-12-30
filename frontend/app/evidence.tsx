'use client';

import { useEffect, useRef, useState } from 'react';
import type { PDFDocumentProxy, RenderTask } from 'pdfjs-dist';
import type { Page } from './review';

type Glyph = { id: string; text: string; bbox: [number, number, number, number]; provenance: { engine: string; object_index: number } };
type Evidence = { document_id: string; page: number; width: number; height: number; coordinate_system: string; glyphs: Glyph[] };
type Group = { id: string; page: number; glyphs: Glyph[]; original: string; value: string; header: Glyph[]; assertions: boolean; decision: 'unreviewed' | 'approved' | 'rejected' };

export default function EvidenceWorkspace({ file, pdf, pages, current, move, lang, documentId, onDirty }: { file: File; pdf: PDFDocumentProxy; pages: Page[]; current: number; move: (n: number) => void; lang: 'en' | 'fa'; documentId: string; onDirty: () => void }) {
  const [evidence, setEvidence] = useState<Evidence | null>(null);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<string[]>([]);
  const [groups, setGroups] = useState<Group[]>([]);
  const [active, setActive] = useState<string | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const fa = lang === 'fa';
  const group = groups.find(g => g.id === active);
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
  function update(change: Partial<Group>) { if (group) setGroups(gs => gs.map(g => g.id === group.id ? { ...g, ...change } : g)); }
  function propose() {
    if (!chosen.length) return;
    const g: Group = { id: crypto.randomUUID(), page: current + 1, glyphs: chosen, original: chosen.map(x => x.text).join(''), value: chosen.map(x => x.text).join(''), header: [], assertions: false, decision: 'unreviewed' };
    onDirty(); setGroups(gs => [...gs, g]); setActive(g.id); setSelected([]);
  }
  function download() {
    const approved = groups.filter(g => g.decision === 'approved' && g.assertions && g.header.length > 0);
    const url = URL.createObjectURL(new Blob([JSON.stringify({ document_id: documentId, groups: approved }, null, 2)], { type: 'application/json' }));
    const a = document.createElement('a'); a.href = url; a.download = 'evidence-reviewed.json'; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  return <section aria-label={fa ? 'بررسی شواهد' : 'Evidence review'}>
    <div className="mb-4 rounded-lg bg-amber-50 p-4 text-amber-950"><strong>{fa ? 'آزمایشی · بررسی انسانی لازم است' : 'Experimental · Human review required'}</strong><p>{fa ? 'گروه‌بندی و ارتباط عنوان خودکار نیست. تأیید، گواهی ماشینی صحت نیست.' : 'Grouping and header links are never inferred. Approval is a human decision, not a machine certification.'}</p></div>
    <div className="mb-4 flex flex-wrap gap-2"><button className="rounded border p-2" onClick={() => move(-1)} disabled={current === 0}>{fa ? 'صفحه قبل' : 'Previous page'}</button><span className="p-2" dir="ltr">{current + 1} / {pages.length}</span><button className="rounded border p-2" onClick={() => move(1)} disabled={current === pages.length - 1}>{fa ? 'صفحه بعد' : 'Next page'}</button><button className="rounded border p-2" onClick={download}>{fa ? 'دریافت شواهد تأییدشده' : 'Download approved evidence'}</button></div>
    {error && <p role="alert" className="mb-4 rounded bg-red-50 p-3 text-red-900">{error}</p>}
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1.7fr)_minmax(300px,0.8fr)]"><div className="overflow-auto bg-slate-200 p-4"><div className="relative mx-auto w-full max-w-[900px]" dir="ltr"><canvas ref={canvas} className="block h-auto w-full" aria-label={`Page ${current + 1}`} />{evidence?.glyphs.map(g => { const [x0,y0,x1,y1] = g.bbox; return <button key={g.id} aria-label={`Glyph ${g.text} ${g.provenance.object_index}`} aria-pressed={selected.includes(g.id)} title={`${g.text} (${g.bbox.map(n => n.toFixed(2)).join(', ')})`} onClick={() => setSelected(s => s.includes(g.id) ? s.filter(id => id !== g.id) : [...s, g.id])} className="absolute border border-transparent hover:border-blue-600 focus:border-blue-700 focus:outline-2 focus:outline-blue-700 aria-pressed:border-amber-700 aria-pressed:bg-amber-300/60" style={{left:`${100*x0/evidence.width}%`,top:`${100*y0/evidence.height}%`,width:`${100*(x1-x0)/evidence.width}%`,height:`${100*(y1-y0)/evidence.height}%`}} />; })}</div></div>
    <div className="rounded border bg-white p-4"><h2 className="font-bold">{fa ? 'شواهد انتخاب‌شده' : 'Selected evidence'}</h2><p className="text-sm">{fa ? 'برای انتخاب، نویسه‌ها را در صفحه فعال کنید.' : 'Select glyphs on the page. Order below follows the PDF source, not a reading order.'}</p>{!chosen.length && <p className="my-2 text-sm text-slate-500">{fa ? 'نویسه‌ای انتخاب نشده است.' : 'No glyphs selected.'}</p>}<ul className="max-h-40 overflow-auto text-sm" dir="ltr">{chosen.map(g => <li key={g.id}><bdi>{JSON.stringify(g.text)}</bdi> · <bdi dir="ltr">[{g.bbox.map(n => n.toFixed(2)).join(', ')}] pt · #{g.provenance.object_index}</bdi></li>)}</ul><button className="my-3 rounded border p-2" disabled={!chosen.length} onClick={propose}>{fa ? 'پیشنهاد گروه' : 'Propose group'}</button>
    <h3 className="font-bold">{fa ? 'گروه‌های این صفحه' : 'Groups on this page'}</h3>{groups.filter(g => g.page === current + 1).map(g => <button key={g.id} className="m-1 rounded border p-2" onClick={() => setActive(g.id)}>{g.original} · {g.decision}</button>)}
    {group && <div className="mt-3 border-t pt-3"><p>{fa ? 'متن اصلی' : 'Original'}: <b dir="auto">{group.original}</b></p><p className="text-xs break-all">{group.glyphs.map(g => g.id).join(', ')}</p><label className="my-2 block">{fa ? 'مقدار بازبینی‌شده' : 'Reviewed value'}<input className="block w-full rounded border p-2" value={group.value} onChange={e => update({ value: e.target.value, decision: 'unreviewed' })} /></label><p>{fa ? 'عنوان فیزیکی' : 'Physical header'}: {group.header.length ? group.header.map(g => g.text).join('') : (fa ? 'نامشخص' : 'Unresolved')}</p><button className="my-2 rounded border p-2" disabled={!chosen.length} onClick={() => { update({ header: chosen, assertions: false, decision: 'unreviewed' }); setSelected([]); }}>{fa ? 'پیوند نویسه‌های انتخاب‌شده به عنوان' : 'Link selected glyphs as physical header'}</button><label className="my-2 block"><input type="checkbox" checked={group.assertions} onChange={e => update({ assertions: e.target.checked, decision: 'unreviewed' })} /> {fa ? 'خط، سلول، جهت، پیوستگی و ارتباط عنوان را مستقلاً بررسی کردم.' : 'I independently checked line, cell, direction, continuity and header association.'}</label><p>{fa ? 'وضعیت' : 'Status'}: <strong>{group.decision}</strong> · {group.assertions && group.header.length ? (fa ? 'آماده بررسی انسانی' : 'Human review ready') : (fa ? 'نامشخص · نیازمند بررسی' : 'Unresolved · review required')}</p><div className="flex gap-2"><button className="rounded border p-2" disabled={!group.assertions || !group.header.length || !group.value.trim()} onClick={() => update({ decision: 'approved' })}>{fa ? 'پذیرش' : 'Accept'}</button><button className="rounded border p-2" onClick={() => update({ decision: 'rejected' })}>{fa ? 'رد' : 'Reject'}</button></div></div>}</div></div>
  </section>;
}
