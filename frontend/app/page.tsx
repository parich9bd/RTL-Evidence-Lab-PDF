'use client';

import { useEffect, useRef, useState } from 'react';
import type { PDFDocumentProxy, RenderTask } from 'pdfjs-dist';

import EvidenceWorkspace from './evidence';
import { Icon, Mark } from './visuals';
import { auditRecords, exportData, initialReview, reviewedCsv, type Decision, type Page, type Reviews } from './review';

const copy = {
  en: { title: 'RTL Evidence Lab', subtitle: 'A local workspace for document evidence', local: 'LOCAL WORKSPACE', choose: 'Choose PDF', none: 'No document selected', opening: 'Opening document…', ready: 'Document ready', error: 'Unable to open this document', doc: 'Source document', results: 'Extracted values', hint: 'Select a value to locate it on the page.', empty: 'Choose a PDF to inspect its evidence.', noValues: 'No values detected on this page. The layout may be unsupported.', scanned: 'Scanned page · Human review required', mixed: 'Mixed image/text page · Human review required', mixedDetail: 'This page contains both text and images. Extraction and approval are disabled for the whole page.', scannedDetail: 'No selectable text was detected. Scanned-page extraction is unsupported; experimental OCR is not run in this workspace.', previous: 'Previous page', next: 'Next page', page: 'Page', unassigned: 'Unassigned header', assigned: 'Assigned', review: 'Review', abstain: 'Abstain', renderError: 'Could not render this page.', reviewPanel: 'Human review', originalValue: 'Original value', originalHeader: 'Original header', proposedValue: 'Proposed value', proposedHeader: 'Proposed header', unreviewed: 'Unreviewed', approved: 'Approved', rejected: 'Rejected', approve: 'Approve', reject: 'Reject', reset: 'Mark unreviewed', progress: 'Review progress', audit: 'Download audit JSON', reviewedJson: 'Download reviewed JSON', reviewedCsv: 'Download reviewed CSV', confirmChange: 'Changing documents will discard the current review, including any unsaved session changes. Continue?', decision: 'Human decision', csvNote: 'CSV fields are prefixed with an apostrophe to protect spreadsheet text. JSON preserves exact strings.' },
  fa: { title: 'آزمایشگاه شواهد', subtitle: 'فضای محلی بررسی شواهد سند', local: 'فضای کاری محلی', choose: 'انتخاب PDF', none: 'سندی انتخاب نشده است', opening: 'در حال باز کردن سند…', ready: 'سند آماده است', error: 'باز کردن سند ممکن نشد', doc: 'سند اصلی', results: 'مقادیر استخراج‌شده', hint: 'برای دیدن محل هر مقدار، آن را انتخاب کنید.', empty: 'برای بررسی شواهد، یک PDF انتخاب کنید.', noValues: 'مقداری در این صفحه یافت نشد. ممکن است قالب سند پشتیبانی نشود.', scanned: 'صفحه اسکن‌شده · بررسی انسانی لازم است', mixed: 'صفحه ترکیبی تصویر و متن · بررسی انسانی لازم است', mixedDetail: 'این صفحه شامل متن و تصویر است. استخراج و تأیید برای کل صفحه غیرفعال است.', scannedDetail: 'متن قابل انتخاب یافت نشد. استخراج صفحات اسکن‌شده پشتیبانی نمی‌شود و OCR آزمایشی در این محیط اجرا نمی‌شود.', previous: 'صفحه قبل', next: 'صفحه بعد', page: 'صفحه', unassigned: 'عنوان نامشخص', assigned: 'اختصاص‌یافته', review: 'نیازمند بررسی', abstain: 'بدون انتساب', renderError: 'نمایش این صفحه ممکن نشد.', reviewPanel: 'بررسی انسانی', originalValue: 'مقدار اصلی', originalHeader: 'عنوان اصلی', proposedValue: 'مقدار پیشنهادی', proposedHeader: 'عنوان پیشنهادی', unreviewed: 'بررسی‌نشده', approved: 'تأییدشده', rejected: 'ردشده', approve: 'تأیید', reject: 'رد', reset: 'علامت‌گذاری بررسی‌نشده', progress: 'پیشرفت بررسی', audit: 'دریافت گزارش JSON', reviewedJson: 'دریافت JSON تأییدشده', reviewedCsv: 'دریافت CSV تأییدشده', confirmChange: 'با تغییر سند، بررسی فعلی و تغییرات ذخیره‌نشده نشست حذف می‌شود. ادامه می‌دهید؟', decision: 'تصمیم انسانی', csvNote: 'برای محافظت در صفحه‌گسترده، فیلدهای CSV با آپاستروف شروع می‌شوند. متن دقیق در JSON حفظ می‌شود.' },
};

export default function Home() {
  const [dragging, setDragging] = useState(false);
  const [mode, setMode] = useState<'extraction' | 'evidence'>('extraction');
  const [evidenceDirty, setEvidenceDirty] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [lang, setLang] = useState<'en' | 'fa'>('en');
  const t = copy[lang];
  const [documentId, setDocumentId] = useState('');
  const [reviews, setReviews] = useState<Reviews>({});
  const [pages, setPages] = useState<Page[]>([]);
  const [current, setCurrent] = useState(0);
  const [selected, setSelected] = useState<number | null>(null);
  const [name, setName] = useState('');
  const [state, setState] = useState<'empty' | 'loading' | 'ready' | 'error'>('empty');
  const [error, setError] = useState('');
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const sequence = useRef(0);
  const page = pages[current];
  useEffect(() => { document.documentElement.lang = lang; document.documentElement.dir = lang === 'fa' ? 'rtl' : 'ltr'; }, [lang]);
  useEffect(() => {
    if (!pdf || !page || !canvas.current) return;
    let task: RenderTask | undefined;
    let cancelled = false;
    (async () => {
      try {
        const p = await pdf.getPage(current + 1);
        if (cancelled || !canvas.current) return;
        const viewport = p.getViewport({ scale: 1.5 });
        const ctx = canvas.current.getContext('2d');
        if (!ctx) throw new Error('Canvas unavailable');
        canvas.current.width = viewport.width; canvas.current.height = viewport.height;
        task = p.render({ canvasContext: ctx, viewport });
        await task.promise;
      } catch { if (!cancelled) { setError(t.renderError); setState('error'); } }
    })();
    return () => { cancelled = true; task?.cancel(); };
  }, [pdf, page, current, t.renderError, mode]);
  async function open(file: File, nextMode: 'extraction' | 'evidence' = 'extraction') {
    const id = ++sequence.current;
    setFile(file); setMode(nextMode); setEvidenceDirty(false);
    setState('loading'); setError(''); setName(file.name); setPages([]); setReviews({}); setDocumentId(''); setPdf(null); setSelected(null); setCurrent(0);
    try {
      const [response, bytes, pdfjs] = await Promise.all([
        fetch(`http://127.0.0.1:${process.env.NEXT_PUBLIC_API_PORT || '8000'}/api/inspect`, { method: 'POST', headers: { 'Content-Type': 'application/pdf' }, body: file }),
        file.arrayBuffer(), import('pdfjs-dist'),
      ]);
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || t.error);
      pdfjs.GlobalWorkerOptions.workerSrc = '/pdf.worker.min.mjs';
      const document = await pdfjs.getDocument({ data: bytes }).promise;
      if (id !== sequence.current) { await document.destroy(); return; }
      if (document.numPages !== result.pages.length || !result.pages.length) throw new Error(t.error);
      setDocumentId(result.document_id); setPages(result.pages); setPdf(document); setState('ready');
    } catch (e) { if (id === sequence.current) { setError(e instanceof Error ? e.message : t.error); setState('error'); } }
  }
  const records = auditRecords(pages, reviews);
  const selectedCell = selected === null ? null : page?.cells[selected];
  const selectedReview = selectedCell ? reviews[selectedCell.id] ?? initialReview(selectedCell) : null;
  function updateReview(change: Partial<ReturnType<typeof initialReview>>) {
    if (!selectedCell) return;
    setReviews(previous => ({ ...previous, [selectedCell.id]: { ...(previous[selectedCell.id] ?? initialReview(selectedCell)), ...change } }));
  }
  function download(kind: 'audit' | 'reviewed' | 'csv') {
    const data = exportData(documentId, pages, reviews);
    const contents = kind === 'csv' ? reviewedCsv(data.reviewed.cells) : JSON.stringify(data[kind], null, 2);
    const url = URL.createObjectURL(new Blob([contents], { type: kind === 'csv' ? 'text/csv;charset=utf-8' : 'application/json' }));
    const anchor = document.createElement('a'); anchor.href = url; anchor.download = kind === 'csv' ? 'reviewed.csv' : `${kind}.json`; anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  const move = (offset: number) => { setCurrent(current + offset); setSelected(null); };
  const canReplace = () => !Object.keys(reviews).length && !evidenceDirty || window.confirm(t.confirmChange);
  async function tryDemo() {
    if (!canReplace()) return;
    try {
      const response = await fetch('/demo/evidence-demo.pdf');
      if (!response.ok) throw new Error(t.error);
      await open(new File([await response.blob()], 'evidence-demo.pdf', { type: 'application/pdf' }), 'evidence');
    } catch (e) { setError(e instanceof Error ? e.message : t.error); setState('error'); }
  }
  const upload = <label className="button button-primary upload-control"><Icon name="upload" />{t.choose}<input className="sr-only" type="file" accept="application/pdf,.pdf" onChange={e => { const f = e.target.files?.[0]; if (f && canReplace()) void open(f); e.target.value = ''; }} /></label>;
  return <main className="min-h-screen" dir={lang === 'fa' ? 'rtl' : 'ltr'}>
    <header className="topbar"><div className="topbar-inner"><div className="identity"><Mark /><div><strong className="identity-title">{t.title}</strong><p>{lang === 'fa' ? 'فضای بررسی اسناد' : 'DOCUMENT REVIEW WORKSPACE'}</p></div></div><div className="top-actions"><span className="local-indicator"><span />{lang === 'fa' ? 'محلی و خصوصی' : 'LOCAL & PRIVATE'}</span><button className="language-switch" onClick={() => setLang(lang === 'en' ? 'fa' : 'en')} aria-label={lang === 'en' ? 'Switch to Persian' : 'Switch to English'}>{lang === 'en' ? 'فارسی' : 'English'}</button></div></div></header>
    <div className="app-shell">
      {state === 'empty' ? <>
        <section className={`welcome ${dragging ? 'is-dragging' : ''}`} onDragOver={e => { e.preventDefault(); setDragging(true); }} onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setDragging(false); }} onDrop={e => { e.preventDefault(); setDragging(false); const f = e.dataTransfer.files[0]; if (f && canReplace()) void open(f); }}>
          <div className="welcome-copy">
            <h1>{lang === 'fa' ? 'جدول‌های PDF را بررسی کنید و خروجی تأییدشده بگیرید.' : 'Review PDF tables. Export verified data.'}</h1>
            <p className="hero-description">{lang === 'fa' ? 'اعداد فایل‌های PDF دیجیتال فارسی و انگلیسی را بررسی کنید، به عنوان ستون اصلی پیوند دهید، اصلاح کنید و خروجی JSON بازبینی‌شده توسط انسان بگیرید.' : 'Inspect numbers in Persian and English digital PDFs, link them to their original column headers, correct them and export human-reviewed JSON.'}</p>
            <div className="drop-zone"><Icon name="upload" /><div><strong>{lang === 'fa' ? 'PDF را اینجا رها کنید' : 'Drop a PDF here'}</strong><p>{lang === 'fa' ? 'فقط PDF دیجیتال؛ بررسی و تأیید دستی لازم است.' : 'Digital PDFs only. Manual review and approval required.'}</p><div className="hero-actions">{upload}<button className="button button-secondary" onClick={() => void tryDemo()}><Icon name="file" />{lang === 'fa' ? 'آزمایش PDF نمونه' : 'Try sample PDF'}</button></div></div></div>
            <p className="privacy-note">{lang === 'fa' ? 'پردازش به‌صورت محلی روی دستگاه شما انجام می‌شود.' : 'Processed locally on your device.'}</p>
          </div>
          <figure className="product-preview"><figcaption>{lang === 'fa' ? 'نمای واقعی فضای کار با داده‌های ساختگی' : 'Actual workspace with synthetic sample data'}</figcaption><img src="/preview-workspace.png" alt={lang === 'fa' ? 'نمونه سند PDF و بخش بررسی شواهد' : 'Sample PDF and evidence review workspace'} /></figure>
        </section>
        <section className="how-it-works" aria-labelledby="how-title"><h2 id="how-title">{lang === 'fa' ? 'روش کار' : 'How it works'}</h2><div className="steps"><article><Icon name="file"/><h3>{lang === 'fa' ? '۱. بارگذاری PDF' : '1. Upload PDF'}</h3><p>{lang === 'fa' ? 'یک PDF دیجیتال فارسی یا انگلیسی انتخاب کنید.' : 'Choose a digital PDF in Persian or English.'}</p></article><article><Icon name="eye"/><h3>{lang === 'fa' ? '۲. بررسی و بازبینی' : '2. Inspect and review'}</h3><p>{lang === 'fa' ? 'متن دقیق را بررسی و مقدار را به عنوان فیزیکی ستون پیوند دهید؛ سپس دستی تأیید کنید.' : 'Inspect exact source text, associate values with physical column headers and approve manually.'}</p></article><article><Icon name="download"/><h3>{lang === 'fa' ? '۳. دریافت شواهد' : '3. Export verified evidence'}</h3><p>{lang === 'fa' ? 'شواهد دستی را در JSON دریافت کنید؛ حالت استخراج JSON و CSV نیز دارد.' : 'Export approved evidence as JSON. Extraction mode also offers JSON and CSV.'}</p></article></div></section>
        <footer className="site-footer">{lang === 'fa' ? 'PDF دیجیتال · اسکن و OCR پشتیبانی نمی‌شوند · ' : 'Digital PDF · Scans and OCR are not supported · '}<a href="https://github.com/parich9bd/RTL-Evidence-Lab-PDF">{lang === 'fa' ? 'مخزن و مستندات پروژه' : 'Project repository and documentation'}</a></footer>
      </> : <div className="document-bar"><div className="document-name"><span className="document-icon"><Icon name="file" /></span><div><span className="micro-label">{lang === 'fa' ? 'سند محلی' : 'LOCAL DOCUMENT'}</span><strong dir="auto">{name || t.none}</strong></div></div><div className="document-controls"><span className="document-status" role="status" aria-live="polite">{state === 'loading' ? t.opening : state === 'ready' ? t.ready : ''}</span>{upload}</div></div>}
      {state === 'empty' && <span className="sr-only" role="status" aria-live="polite" />}
      {pages.length > 0 && <div className="mode-bar"><div><span className="micro-label">{lang === 'fa' ? 'فضای کاری' : 'WORKSPACE'}</span><p>{lang === 'fa' ? 'حالت بررسی را انتخاب کنید' : 'Choose how to inspect'}</p></div><div className="mode-tabs"><button className="mode-tab" aria-pressed={mode === 'extraction'} onClick={() => setMode('extraction')}>{lang === 'fa' ? 'استخراج' : 'Extraction mode'}</button><button className="mode-tab" aria-pressed={mode === 'evidence'} onClick={() => setMode('evidence')}>{lang === 'fa' ? 'بررسی شواهد آزمایشی' : 'Experimental evidence review'}</button></div></div>}
      {file && pdf && <div hidden={mode !== 'evidence'}><EvidenceWorkspace key={documentId} documentId={documentId} isActive={mode === 'evidence'} onDirty={setEvidenceDirty} file={file} pdf={pdf} pages={pages} current={current} move={move} lang={lang} /></div>}
      <div hidden={mode !== 'extraction' || state === 'empty'} className="extraction-workspace">
      {state === 'error' && <div role="alert" className="mb-5 rounded-lg border border-red-300 bg-red-50 p-4 text-red-800">{t.error}: {error}</div>}
      {page && page.source !== 'digital' && <div role="note" className="mb-5 rounded-lg border border-amber-400 bg-amber-50 p-4 text-amber-950"><strong>{page.source === 'mixed' ? t.mixed : t.scanned}</strong><p className="mt-1 text-sm">{page.source === 'mixed' ? t.mixedDetail : t.scannedDetail}</p></div>}
      {pages.length > 0 && <div className="mb-5 rounded-xl border border-slate-200 bg-white p-4"><strong>{t.progress}</strong><p className="my-2 text-sm" data-testid="progress">{t.approved}: {records.filter(r => r.decision === 'approved').length} · {t.rejected}: {records.filter(r => r.decision === 'rejected').length} · {t.unreviewed}: {records.filter(r => r.decision === 'unreviewed').length}</p><div className="flex flex-wrap gap-2">{(['audit', 'reviewed', 'csv'] as const).map(kind => <button key={kind} onClick={() => download(kind)} className="rounded border border-teal-700 px-3 py-2 text-sm text-teal-900">{kind === 'audit' ? t.audit : kind === 'reviewed' ? t.reviewedJson : t.reviewedCsv}</button>)}</div><p className="mt-2 text-xs text-slate-600">{t.csvNote}</p></div>}
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.7fr)_minmax(300px,0.8fr)]">
        <section className="overflow-hidden rounded-xl border border-slate-200 bg-white" aria-label={t.doc}><div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 p-4"><h2 className="font-bold">{t.doc}</h2><nav className="flex items-center gap-3" aria-label={t.page}><button className="rounded border border-slate-300 px-3 py-1" disabled={!page || current === 0} onClick={() => move(-1)} aria-label={t.previous}>‹</button><span className="text-sm" dir="ltr">{page ? `${current + 1} / ${pages.length}` : '—'}</span><button className="rounded border border-slate-300 px-3 py-1" disabled={!page || current === pages.length - 1} onClick={() => move(1)} aria-label={t.next}>›</button></nav></div><div className="flex min-h-[360px] justify-center overflow-auto bg-[#e4ebea] p-5">{page ? <div className="relative h-fit w-full max-w-[900px] shadow-lg" dir="ltr"><canvas ref={canvas} className="block h-auto w-full" aria-label={`${t.page} ${current + 1}`} />{selected !== null && (() => { const [x0,y0,x1,y1] = page.cells[selected].bbox; return <div data-testid="highlight" aria-hidden="true" className="pointer-events-none absolute bg-amber-300/50 outline-2 outline-amber-600" style={{left:`${100*x0/page.width}%`,top:`${100*y0/page.height}%`,width:`${100*(x1-x0)/page.width}%`,height:`${100*(y1-y0)/page.height}%`}} />; })()}</div> : <p className="self-center text-sm text-slate-500">{state === 'loading' ? t.opening : t.empty}</p>}</div></section>
        <section className="rounded-xl border border-slate-200 bg-white" aria-label={t.results}><div className="flex items-center justify-between p-5 pb-2"><h2 className="font-bold">{t.results}</h2><span className="rounded-full bg-teal-50 px-3 py-1 text-sm font-bold text-teal-800">{page?.cells.length || 0}</span></div><p className="px-5 pb-4 text-sm text-slate-500">{t.hint}</p><div className="max-h-[720px] overflow-auto px-3 pb-4">{!page ? <p className="px-2 text-sm text-slate-500">{t.empty}</p> : !page.cells.length ? <p className="px-2 text-sm text-slate-500">{t.noValues}</p> : page.cells.map((cell, i) => <button key={i} aria-pressed={selected === i} onClick={() => setSelected(i)} className={`mb-2 flex w-full items-center justify-between gap-3 rounded-lg border p-3 text-start ${selected === i ? 'border-teal-700 bg-teal-50' : 'border-slate-200 hover:bg-slate-50'}`}><span className="min-w-0"><span className="block text-sm text-slate-500" dir="auto">{cell.header || t.unassigned}</span><span className="block break-all font-bold" dir="auto">{cell.value}</span></span><span className="shrink-0 rounded-full bg-amber-50 px-2 py-1 text-xs text-amber-900">{t[cell.status]}</span></button>)}</div>{selectedCell && selectedReview && <div className="border-t border-slate-200 p-5" aria-label={t.reviewPanel} role="region"><h3 className="mb-3 font-bold">{t.reviewPanel}</h3><dl className="mb-3 text-sm"><dt className="text-slate-500">{t.originalHeader}</dt><dd dir="auto" className="mb-2 break-all">{selectedCell.header ?? t.unassigned}</dd><dt className="text-slate-500">{t.originalValue}</dt><dd dir="auto" className="break-all">{selectedCell.value}</dd></dl><label className="mb-3 block text-sm">{t.proposedHeader}<input dir="auto" className="mt-1 block w-full rounded border border-slate-400 p-2" value={selectedReview.proposedHeader} onChange={e => updateReview({ proposedHeader: e.target.value, decision: 'unreviewed' })} /></label><label className="mb-3 block text-sm">{t.proposedValue}<input dir="auto" className="mt-1 block w-full rounded border border-slate-400 p-2" value={selectedReview.proposedValue} onChange={e => updateReview({ proposedValue: e.target.value, decision: 'unreviewed' })} /></label><p className="mb-2 text-sm">{t.decision}: <strong>{t[selectedReview.decision]}</strong></p><div className="flex flex-wrap gap-2">{([['approved', t.approve], ['rejected', t.reject], ['unreviewed', t.reset]] as [Decision, string][]).map(([decision, label]) => <button key={decision} aria-pressed={selectedReview.decision === decision} className="rounded border border-teal-700 px-3 py-2 text-sm aria-pressed:bg-teal-100" onClick={() => updateReview({ decision })}>{label}</button>)}</div></div>}</section>
      </div>
      </div>
    </div>
  </main>;
}
