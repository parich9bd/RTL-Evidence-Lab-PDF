'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import type { PDFDocumentProxy, RenderTask } from 'pdfjs-dist';

import EvidenceWorkspace from './evidence';
import Account from './account';
import Documents from './documents';
import { documentRequest, uploadDocument, type DocumentRecord } from './document-api';
import { restoreSession, type Evidence, type Group } from './session';
import ProductExplanation, { WorkflowAnimation } from './product-explanation';
import { Icon, Mark } from './visuals';
import { auditRecords, exportData, initialReview, reviewedCsv, type Decision, type Page, type Reviews } from './review';

const copy = {
  en: { title: 'RTL Evidence Lab', subtitle: 'A local workspace for document evidence', local: 'LOCAL WORKSPACE', choose: 'Choose PDF', none: 'No document selected', opening: 'Opening document…', ready: 'Document ready', error: 'Unable to open this document', doc: 'Source document', results: 'Extracted values', hint: 'Select a value to locate it on the page.', empty: 'Choose a PDF to inspect its evidence.', noValues: 'No values detected on this page. The layout may be unsupported.', scanned: 'Scanned page · Human review required', mixed: 'Mixed image/text page · Human review required', mixedDetail: 'This page contains both text and images. Extraction and approval are disabled for the whole page.', scannedDetail: 'No selectable text was detected. Scanned-page extraction is unsupported; experimental OCR is not run in this workspace.', previous: 'Previous page', next: 'Next page', page: 'Page', unassigned: 'Unassigned header', assigned: 'Assigned', review: 'Review', abstain: 'Abstain', renderError: 'Could not render this page.', reviewPanel: 'Human review', originalValue: 'Original value', originalHeader: 'Original header', proposedValue: 'Proposed value', proposedHeader: 'Proposed header', unreviewed: 'Unreviewed', approved: 'Approved', rejected: 'Rejected', approve: 'Approve', reject: 'Reject', reset: 'Mark unreviewed', progress: 'Review progress', audit: 'Download audit JSON', reviewedJson: 'Download reviewed JSON', reviewedCsv: 'Download reviewed CSV', confirmChange: 'Changing documents will discard the current review, including any unsaved session changes. Continue?', decision: 'Human decision', csvNote: 'CSV fields are prefixed with an apostrophe to protect spreadsheet text. JSON preserves exact strings.' },
  fa: { title: 'آزمایشگاه شواهد', subtitle: 'فضای محلی بررسی شواهد سند', local: 'فضای کاری محلی', choose: 'انتخاب PDF', none: 'سندی انتخاب نشده است', opening: 'در حال باز کردن سند…', ready: 'سند آماده است', error: 'باز کردن سند ممکن نشد', doc: 'سند اصلی', results: 'مقادیر استخراج‌شده', hint: 'برای دیدن محل هر مقدار، آن را انتخاب کنید.', empty: 'برای بررسی شواهد، یک PDF انتخاب کنید.', noValues: 'مقداری در این صفحه یافت نشد. ممکن است قالب سند پشتیبانی نشود.', scanned: 'صفحه اسکن‌شده · بررسی انسانی لازم است', mixed: 'صفحه ترکیبی تصویر و متن · بررسی انسانی لازم است', mixedDetail: 'این صفحه شامل متن و تصویر است. استخراج و تأیید برای کل صفحه غیرفعال است.', scannedDetail: 'متن قابل انتخاب یافت نشد. استخراج صفحات اسکن‌شده پشتیبانی نمی‌شود و OCR آزمایشی در این محیط اجرا نمی‌شود.', previous: 'صفحه قبل', next: 'صفحه بعد', page: 'صفحه', unassigned: 'عنوان نامشخص', assigned: 'اختصاص‌یافته', review: 'نیازمند بررسی', abstain: 'بدون انتساب', renderError: 'نمایش این صفحه ممکن نشد.', reviewPanel: 'بررسی انسانی', originalValue: 'مقدار اصلی', originalHeader: 'عنوان اصلی', proposedValue: 'مقدار پیشنهادی', proposedHeader: 'عنوان پیشنهادی', unreviewed: 'بررسی‌نشده', approved: 'تأییدشده', rejected: 'ردشده', approve: 'تأیید', reject: 'رد', reset: 'علامت‌گذاری بررسی‌نشده', progress: 'پیشرفت بررسی', audit: 'دریافت گزارش JSON', reviewedJson: 'دریافت JSON تأییدشده', reviewedCsv: 'دریافت CSV تأییدشده', confirmChange: 'با تغییر سند، بررسی فعلی و تغییرات ذخیره‌نشده نشست حذف می‌شود. ادامه می‌دهید؟', decision: 'تصمیم انسانی', csvNote: 'برای محافظت در صفحه‌گسترده، فیلدهای CSV با آپاستروف شروع می‌شوند. متن دقیق در JSON حفظ می‌شود.' },
};

export default function Home() {
  const [email, setEmail] = useState<string | null>(null);
  const [showDocuments, setShowDocuments] = useState(false);
  const [savedId, setSavedId] = useState<string | null>(null);
  const [workspaceVersion, setWorkspaceVersion] = useState(0);
  const [initialGroups, setInitialGroups] = useState<Group[] | undefined>();
  const [saveError, setSaveError] = useState('');
  const [dragging, setDragging] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const drawer = useRef<HTMLDialogElement>(null);
  const uploadInput = useRef<HTMLInputElement>(null);
  const requestedMode = useRef<'extraction' | 'evidence'>('extraction');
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
  const accountRef = useRef<string | null>(null);
  const accountGeneration = useRef(0);
  const onAccount = useCallback((next: string | null) => {
    const previous = accountRef.current;
    if (previous !== next) {
      accountGeneration.current++;
      accountRef.current = next;
      if (previous !== null) {
        setShowDocuments(false); setSavedId(null); setInitialGroups(undefined);
        ++sequence.current; setState('empty'); setFile(null); setPdf(null); setPages([]); setReviews({}); setEvidenceDirty(false); setName(''); setDocumentId('');
      }
    }
    setEmail(next); if (next) setSaveError('');
  }, []);
  const onExpired = useCallback(() => {
    accountGeneration.current++;
    setShowDocuments(false); setEmail(null);
    setSaveError(lang === 'fa' ? 'نشست منقضی شد. برای ذخیره دوباره وارد شوید؛ بررسی فعلی باز می‌ماند.' : 'Session expired. Log in again to save; your current review remains open.');
  }, [lang]);
  useEffect(() => {
    const warn = (event: BeforeUnloadEvent) => { if (evidenceDirty || Object.keys(reviews).length) { event.preventDefault(); event.returnValue = ''; } };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [evidenceDirty, reviews]);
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
  async function open(file: File, nextMode: 'extraction' | 'evidence' = 'extraction', saved: string | null = null, restored?: Group[]) {
    const id = ++sequence.current;
    setWorkspaceVersion(v => v + 1); setFile(file); setMode(nextMode); setEvidenceDirty(false); setSavedId(saved); setInitialGroups(restored); setShowDocuments(false);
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
    } catch (e) { if (id === sequence.current) { setError(e instanceof TypeError ? (lang === 'fa' ? 'اتصال به سرویس ممکن نیست. دستور اجرای محلی را اجرا کنید.' : 'API unreachable. Start both services with ./scripts/dev.sh.') : e instanceof Error ? e.message : t.error); setState('error'); } }
  }
  async function resumeDocument(doc: DocumentRecord) {
    if (!canReplace()) return;
    const accountAtStart = accountGeneration.current;
    const info = await (await documentRequest(`/${doc.id}`)).json();
    const bytes = await (await documentRequest(`/${doc.id}/download`)).arrayBuffer();
    const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))).map(b => b.toString(16).padStart(2, '0')).join('');
    if (hash !== info.source_sha256 || hash !== doc.source_sha256) throw new Error('PDF hash mismatch');
    const candidate = new File([bytes], info.filename, { type: 'application/pdf' });
    const inspection = await fetch(`http://127.0.0.1:${process.env.NEXT_PUBLIC_API_PORT || '8000'}/api/inspect`, { method: 'POST', headers: { 'Content-Type': 'application/pdf' }, body: candidate, cache: 'no-store' });
    const inspected = await inspection.json();
    if (!inspection.ok || inspected.document_id !== hash || inspected.pages.length !== info.page_count) throw new Error('PDF page count or hash mismatch');
    const restored = await restoreSession(info.session, hash, info.page_count, async page => {
      const response = await fetch(`http://127.0.0.1:${process.env.NEXT_PUBLIC_API_PORT || '8000'}/api/evidence/${page}`, { method: 'POST', headers: { 'Content-Type': 'application/pdf' }, body: candidate, cache: 'no-store' });
      if (!response.ok) throw new Error('Evidence extraction failed');
      return await response.json() as Evidence;
    });
    const pdfjs = await import('pdfjs-dist');
    pdfjs.GlobalWorkerOptions.workerSrc = '/pdf.worker.min.mjs';
    const document = await pdfjs.getDocument({ data: bytes.slice(0) }).promise;
    if (document.numPages !== info.page_count) { await document.destroy(); throw new Error('PDF page count mismatch'); }
    if (accountAtStart !== accountGeneration.current) { await document.destroy(); return; }
    ++sequence.current;
    setWorkspaceVersion(v => v + 1); setFile(candidate); setMode('evidence'); setEvidenceDirty(false); setSavedId(doc.id); setInitialGroups(restored); setShowDocuments(false);
    setError(''); setName(info.filename); setPages(inspected.pages); setReviews({}); setDocumentId(hash); setPdf(document); setSelected(null); setCurrent(0); setState('ready');
  }
  async function saveDocument() {
    if (!file) return;
    setSaveError('');
    const accountAtStart = accountGeneration.current; const fileAtStart = sequence.current;
    try { const response = await uploadDocument(file); const doc = await response.json(); if (accountAtStart === accountGeneration.current && fileAtStart === sequence.current) setSavedId(doc.id); }
    catch (e) { const message = e instanceof Error ? e.message : ''; if (accountAtStart !== accountGeneration.current || fileAtStart !== sequence.current) return; if (message === 'SESSION_EXPIRED') { onExpired(); return; } setSaveError(message === 'DUPLICATE' ? (lang === 'fa' ? 'این سند قبلاً ذخیره شده است.' : 'This document is already saved. Resume it from My Documents.') : (lang === 'fa' ? 'ذخیره سند ناموفق بود.' : 'Could not save document. Your review remains open.')); }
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
  function goHome(id: string) {
    drawer.current?.close();
    if (state !== 'empty') {
      if (!canReplace()) return;
      ++sequence.current; setState('empty'); setFile(null); setPdf(null); setPages([]); setReviews({}); setEvidenceDirty(false);
    }
    window.setTimeout(() => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' }), 0);
  }
  function goWorkspace(next: 'extraction' | 'evidence', resume = false) {
    drawer.current?.close();
    if (!pages.length) { requestedMode.current = next; uploadInput.current?.click(); return; }
    setMode(next);
    window.setTimeout(() => document.getElementById(resume ? 'session-actions' : 'workspace')?.scrollIntoView({ behavior: 'smooth' }), 0);
  }
  const repo = 'https://github.com/parich9bd/RTL-Evidence-Lab-PDF';
  const docs = `${repo}/blob/feature/premium-evidence-ui`;
  const external = (event: React.MouseEvent<HTMLAnchorElement>) => { if (!canReplace()) event.preventDefault(); };
  const sidebar = <nav className="side-nav" aria-label={lang === 'fa' ? 'ناوبری اصلی' : 'Main navigation'}>
    <div className="nav-group"><p>{lang === 'fa' ? 'فضای کاری' : 'WORKSPACE'}</p><button aria-current={pages.length > 0 && mode === 'evidence' ? 'page' : undefined} onClick={() => goWorkspace('evidence')}><Icon name="file"/><span>{lang === 'fa' ? 'بررسی شواهد PDF' : 'PDF Evidence Review'}</span></button><button aria-current={pages.length > 0 && mode === 'extraction' ? 'page' : undefined} onClick={() => goWorkspace('extraction')}><Icon name="eye"/><span>{lang === 'fa' ? 'استخراج' : 'Extraction'}</span></button><button onClick={() => goWorkspace('evidence', true)}><Icon name="restore"/><span>{lang === 'fa' ? 'ادامه نشست' : 'Resume Session'}</span></button></div>
    <div className="nav-group"><p>{lang === 'fa' ? 'راهنما' : 'GUIDE'}</p><button onClick={() => goHome('how-it-works')}><Icon name="check"/><span>{lang === 'fa' ? 'روش کار' : 'How it works'}</span></button><button onClick={() => goHome('output-schema')}><Icon name="file-code"/><span>{lang === 'fa' ? 'ساختار خروجی' : 'Output Schema'}</span></button><button onClick={() => goHome('faq')}><Icon name="file"/><span>{lang === 'fa' ? 'پرسش‌های متداول' : 'FAQ'}</span></button></div>
    <div className="nav-group"><p>{lang === 'fa' ? 'پروژه' : 'PROJECT'}</p><a onClick={external} href={`${docs}/docs/phase093-case-study.md`}><Icon name="file"/><span>{lang === 'fa' ? 'مطالعه موردی' : 'Case Study'}</span></a><a onClick={external} href={`${docs}/docs/phase093-release.md`}><Icon name="file"/><span>{lang === 'fa' ? 'گزارش انتشار' : 'Changelog'}</span></a><a onClick={external} href={`${repo}#limits-and-roadmap`}><Icon name="arrow"/><span>{lang === 'fa' ? 'نقشه راه' : 'Roadmap'}</span></a><a onClick={external} href={repo}><Icon name="github"/><span>GitHub</span></a></div>
  </nav>;
  const upload = <label className="button button-primary upload-control"><Icon name="upload" />{t.choose}<input ref={uploadInput} className="sr-only" type="file" accept="application/pdf,.pdf" onChange={e => { const f = e.target.files?.[0]; if (f && canReplace()) void open(f, requestedMode.current); requestedMode.current = 'extraction'; e.target.value = ''; }} /></label>;
  return <main className="min-h-screen" dir={lang === 'fa' ? 'rtl' : 'ltr'}>
    <header className="topbar"><div className="topbar-inner"><button className="drawer-toggle" aria-label={lang === 'fa' ? 'باز کردن فهرست' : 'Open navigation'} onClick={() => drawer.current?.showModal()}>☰</button><button className="identity" onClick={() => goHome('product')}><Mark /><strong className="identity-title">{t.title}</strong></button><nav className="header-nav" aria-label={lang === 'fa' ? 'پیوندهای سربرگ' : 'Header navigation'}><button onClick={() => goHome('product')}>{lang === 'fa' ? 'محصول' : 'Product'}</button><button onClick={() => goHome('how-it-works')}>{lang === 'fa' ? 'راهنما' : 'Guide'}</button></nav><div className="top-actions"><Account fa={lang === 'fa'} email={email} onAccount={onAccount} onDocuments={() => setShowDocuments(true)} canLogout={canReplace} /><button className="language-switch" onClick={() => setLang(lang === 'en' ? 'fa' : 'en')} aria-label={lang === 'en' ? 'Switch to Persian' : 'Switch to English'}>EN / FA</button><button className="button button-primary header-demo" onClick={() => void tryDemo()}>{lang === 'fa' ? 'آزمایش نمونه' : 'Try Demo'}</button></div></div></header>
    <dialog ref={drawer} className="nav-drawer" aria-label={lang === 'fa' ? 'فهرست ناوبری' : 'Navigation menu'}><div className="drawer-heading"><strong>{t.title}</strong><button onClick={() => drawer.current?.close()} aria-label={lang === 'fa' ? 'بستن فهرست' : 'Close navigation'}><Icon name="close" /></button></div>{sidebar}</dialog>
    <div className={`page-layout ${collapsed ? 'sidebar-collapsed' : ''}`}><aside className="desktop-sidebar"><button className="collapse-nav" onClick={() => setCollapsed(!collapsed)} aria-expanded={!collapsed} aria-label={collapsed ? (lang === 'fa' ? 'باز کردن ناوبری' : 'Expand navigation') : (lang === 'fa' ? 'جمع کردن ناوبری' : 'Collapse navigation')}>{collapsed ? '☰' : '‹'}</button>{!collapsed && sidebar}</aside>
    <div className="app-shell" id="product">
      {saveError && state === 'empty' && <p role="alert" className="feedback feedback-error">{saveError}</p>}
      {showDocuments && email && <Documents key={email} fa={lang === 'fa'} onClose={() => setShowDocuments(false)} onResume={resumeDocument} onExpired={onExpired} onDeleted={id => { if (id === savedId) setSavedId(null); }} />}<div hidden={showDocuments}>{state === 'empty' ? <>
        <section className={`welcome ${dragging ? 'is-dragging' : ''}`} onDragOver={e => { e.preventDefault(); setDragging(true); }} onDragLeave={e => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setDragging(false); }} onDrop={e => { e.preventDefault(); setDragging(false); const f = e.dataTransfer.files[0]; if (f && canReplace()) void open(f); }}>
          <div className="welcome-copy">
            <h1>{lang === 'fa' ? 'جدول‌های PDF را بررسی کنید و خروجی تأییدشده بگیرید.' : 'Review PDF tables. Export approved evidence.'}</h1>
            <p className="hero-description">{lang === 'fa' ? 'اعداد فایل‌های PDF دیجیتال فارسی و انگلیسی را بررسی کنید، به عنوان ستون اصلی پیوند دهید، اصلاح کنید و خروجی JSON بازبینی‌شده توسط انسان بگیرید.' : 'Inspect numbers in Persian and English digital PDFs, link them to their original column headers, correct them and export human-reviewed JSON.'}</p>
            <div className="drop-zone"><Icon name="upload" /><div><strong>{lang === 'fa' ? 'PDF را اینجا رها کنید' : 'Drop a PDF here'}</strong><p>{lang === 'fa' ? 'فقط PDF دیجیتال؛ بررسی و تأیید دستی لازم است.' : 'Digital PDFs only. Manual review and approval required.'}</p><div className="hero-actions">{upload}<button className="button button-secondary" onClick={() => void tryDemo()}><Icon name="file" />{lang === 'fa' ? 'آزمایش PDF نمونه' : 'Try sample PDF'}</button></div></div></div>
            <p className="privacy-note">{lang === 'fa' ? 'در این نسخه، PDF برای پردازش به API محلی ارسال می‌شود.' : 'In this setup, the PDF is sent to the local API for processing.'}</p>
          </div>
          <WorkflowAnimation fa={lang === 'fa'} />
        </section>
        <ProductExplanation fa={lang === 'fa'} onDemo={() => void tryDemo()} onWorkspace={goWorkspace} onExternal={external} />
      </> : <div className="document-bar"><div className="document-name"><span className="document-icon"><Icon name="file" /></span><div><span className="micro-label">{lang === 'fa' ? 'سند محلی' : 'LOCAL DOCUMENT'}</span><strong dir="auto">{name || t.none}</strong></div></div><div className="document-controls"><span className="document-status" role="status" aria-live="polite">{state === 'loading' ? t.opening : state === 'ready' ? t.ready : ''}</span>{upload}{email && file && !savedId && <button className="button button-quiet" onClick={() => void saveDocument()}>{lang === 'fa' ? 'ذخیره سند' : 'Save document'}</button>}{email && savedId && mode === 'extraction' && <span>{lang === 'fa' ? 'بررسی استخراج ذخیره نمی‌شود؛ فقط نشست شواهد قابل ذخیره است.' : 'Extraction reviews are not saved; only evidence review sessions are persisted.'}</span>}{(evidenceDirty || Object.keys(reviews).length > 0) ? <span role="status">{lang === 'fa' ? 'تغییرات ذخیره‌نشده' : 'Unsaved changes'}</span> : email && savedId && <span role="status">{lang === 'fa' ? 'ذخیره‌شده' : 'Saved'}</span>}</div>{saveError && <p role="alert">{saveError}</p>}</div>}
      {state === 'empty' && <span className="sr-only" role="status" aria-live="polite" />}
      {pages.length > 0 && <div className="mode-bar" id="workspace"><div><span className="micro-label">{lang === 'fa' ? 'فضای کاری' : 'WORKSPACE'}</span><p>{lang === 'fa' ? 'حالت بررسی را انتخاب کنید' : 'Choose how to inspect'}</p></div><div className="mode-tabs"><button className="mode-tab" aria-pressed={mode === 'extraction'} onClick={() => setMode('extraction')}>{lang === 'fa' ? 'استخراج' : 'Extraction mode'}</button><button className="mode-tab" aria-pressed={mode === 'evidence'} onClick={() => setMode('evidence')}>{lang === 'fa' ? 'بررسی شواهد آزمایشی' : 'Experimental evidence review'}</button></div></div>}
      {file && pdf && <div hidden={mode !== 'evidence'}><EvidenceWorkspace key={`${documentId}:${workspaceVersion}`} documentId={documentId} isActive={mode === 'evidence'} onDirty={setEvidenceDirty} initialGroups={initialGroups} savedId={email ? savedId : null} onSaved={() => setEvidenceDirty(false)} onExpired={onExpired} file={file} pdf={pdf} pages={pages} current={current} move={move} lang={lang} /></div>}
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
    </div></div>
  </main>;
}
