'use client';

import { useState } from 'react';
import Image from 'next/image';
import sample from '../public/demo/approved-evidence.json';

const group = sample.groups[0];
// A subset of the actual browser-exported synthetic group; the download contains every glyph.
const excerpt = JSON.stringify({ page: group.page, glyphs: [group.glyphs[0]], original: group.original, value: group.value, header: [group.header[0]], assertions: group.assertions, decision: group.decision }, null, 2);

function Code({ text }: { text: string }) {
  return <pre dir="ltr"><code>{text.split(/("(?:[^"\\]|\\.)*"(?=\s*:)|"(?:[^"\\]|\\.)*"|\b(?:true|false|null|\d+(?:\.\d+)?)\b)/g).map((part, i) => <span key={i} className={part.startsWith('"') ? (text && /^".*"$/.test(part) ? (['page', 'glyphs', 'original', 'value', 'header', 'assertions', 'decision', 'id', 'text', 'bbox', 'provenance', 'engine', 'object_index'].includes(part.slice(1, -1)) ? 'code-key' : 'code-string') : '') : /^(true|false|\d)/.test(part) ? 'code-number' : undefined}>{part}</span>)}</code></pre>;
}

export function WorkflowAnimation({ fa }: { fa: boolean }) {
  const [run, setRun] = useState(0);
  return <figure className="workflow-figure"><figcaption>{fa ? 'روند نمونه · PDF به JSON · بررسی انسانی لازم است' : 'Example workflow · PDF to JSON · human review required'}</figcaption><div className="workflow-animation" key={run}>
    <div className="motion-stage" dir="ltr" role="img" aria-label={fa ? 'نمونه نمایشی: انتخاب 0012 و عنوان Count A از PDF، بررسی انسانی و اصلاح فرضی به 0013 در JSON' : 'Illustrative example: select 0012 and its Count A header from the PDF, then human review and a hypothetical correction to 0013 in JSON'}>
      <div className="pdf-file"><div className="file-top"><span className="pdf-badge">PDF</span><span>evidence-demo.pdf</span></div><div className="pdf-page"><Image src="/demo/hero-page.png" alt="" width={1000} height={596} /><div className="scan-line" /><div className="header-highlight" /><div className="glyph-highlights">{group.original.split('').map((digit, i) => <span className={`glyph-highlight glyph-${i}`} key={i}>{digit}</span>)}</div></div><div className="paper-lines"><i /><i /><i /></div></div>
      <div className="transfer"><div className="transfer-line" /><span className="evidence-token">0012</span><div className="checkpoint"><span className="checkpoint-mark">✓</span><strong dir={fa ? 'rtl' : 'ltr'}>{fa ? 'بررسی انسانی لازم است' : 'Human review required'}</strong><small dir={fa ? 'rtl' : 'ltr'}>{fa ? 'تأیید نمایشی' : 'Illustrative confirmation'}</small></div></div>
      <div className="json-file"><div className="json-top"><span className="brace-icon">{'{}'}</span><span>evidence.json</span><b>JSON</b></div><div className="json-code" dir="ltr"><div className="code-row row-1"><em>1</em><span>{'{'}</span></div><div className="code-row row-2"><em>2</em><span>  <b>&quot;original&quot;</b>: <i>&quot;{group.original}&quot;</i>,</span></div><div className="code-row row-3"><em>3</em><span>  <b>&quot;value&quot;</b>: <i>&quot;{group.value}&quot;</i>,</span></div><div className="code-row row-4"><em>4</em><span>  <b>&quot;decision&quot;</b>: <i>&quot;{group.decision}&quot;</i></span></div><div className="code-row row-5"><em>5</em><span>{'}'}<span className="code-cursor" /></span></div></div><div className="correction-note" dir={fa ? 'rtl' : 'ltr'}>{fa ? 'اصلاح فرضی: 0012 ← 0013' : 'Hypothetical correction: 0012 → 0013'}</div></div>
    </div>
  </div><button className="replay" onClick={() => setRun(run + 1)}>{fa ? 'پخش دوباره' : 'Replay animation'}</button></figure>;
}

export default function ProductExplanation({ fa }: { fa: boolean }) {
  const [feedback, setFeedback] = useState('');
  async function copy() { try { await navigator.clipboard.writeText(excerpt); setFeedback(fa ? 'کپی شد' : 'Copied'); } catch { setFeedback(fa ? 'کپی ممکن نشد؛ متن را انتخاب کنید.' : 'Copy failed; select the text to copy.'); } }
  const questions = fa ? [
    ['چه خروجی‌هایی وجود دارد؟', 'شواهد تأییدشده JSON است. نشست بررسی فایل جداگانه‌ای برای ادامه کار است؛ حالت استخراج نیز خروجی JSON و CSV جداگانه دارد.'],
    ['چه سندهایی پشتیبانی می‌شوند؟', 'صفحات دیجیتال دارای متن قابل انتخاب با چیدمان پشتیبانی‌شده. هندسه و ارتباط عنوان‌ها ممکن است گمراه‌کننده باشد.'],
    ['آیا PDF اسکن‌شده یا OCR پشتیبانی می‌شود؟', 'خیر؛ استخراج و تأیید صفحات اسکن‌شده و ترکیبی در این محیط پشتیبانی نمی‌شود.'],
    ['داده‌ها کجا پردازش می‌شوند؟', 'رابط و API محلی روی دستگاه اجرا می‌شوند. هر دو را فقط روی loopback اجرا کنید و فایل‌های مورد اعتماد به کار ببرید.'],
    ['اعداد فارسی و انگلیسی چطور؟', 'رشته اصلی حفظ می‌شود، از جمله صفرهای ابتدایی؛ تفسیر و درستی آن را انسان باید بررسی کند.'],
    ['آیا تأیید انسان ضروری است؟', 'بله. استخراج بدون نظارت پشتیبانی نمی‌شود. ارزیابی اکتشافی با بازبینی هوش مصنوعی شواهد دقت تولیدی نیست.'],
    ['آیا می‌توان نشست را ادامه داد؟', 'نشست را دانلود کنید و همان PDF را باز کنید. تأییدهای قبلی پس از بازیابی نیازمند بازبینی و تأیید دوباره هستند.'],
  ] : [
    ['What formats are available?', 'Approved evidence is JSON. Review-session JSON is a separate file for resuming work; extraction mode has its own JSON and CSV exports.'],
    ['Which documents are supported?', 'Supported digital pages with selectable text. PDF geometry and header associations can be misleading and must be checked.'],
    ['Are scanned PDFs or OCR supported?', 'No. Extraction and approval of scanned and mixed image/text pages are not supported in this workspace.'],
    ['Where is my document processed?', 'The frontend and API run locally on your device. Run both on loopback only and use trusted files.'],
    ['What about Persian and English numerals?', 'Original strings are preserved, including leading zeros. A person must check their meaning and correctness.'],
    ['Is human review required?', 'Yes. Unattended extraction is not supported. The AI-reviewed exploratory pilot is not evidence of production accuracy.'],
    ['Can I resume a review?', 'Download a review session and reopen the exact same PDF. Previous approvals require a fresh review and confirmation after restoring.'],
  ];
  return <div className="education">
    <section className="quick-answer"><h2>{fa ? 'پاسخ کوتاه' : 'The short answer'}</h2><p>{fa ? 'این ابزار شواهد عددی جدول‌های PDF دیجیتال را برای بررسی انسان و خروجی تأییدشده نگه می‌دارد.' : 'This tool keeps numeric evidence from digital PDF tables together for human review and approved export.'}</p><p className="formula" dir={fa ? "rtl" : "ltr"}>{fa ? 'PDF ← بررسی شواهد ← بازبینی انسان ← JSON تأییدشده' : 'PDF → inspect evidence → human review → approved JSON'}</p></section>
    <section className="output-section"><div><h2>{fa ? 'خروجی شامل چیست؟' : 'What the output contains'}</h2><p>{fa ? 'این بخش از خروجی واقعی نمونه ساختگی است؛ فایل کامل شامل همه نویسه‌هاست. مقدار پیشنهادی 0013 یک اصلاح فرضی است.' : 'This excerpt comes from an actual synthetic demo export; the full download includes every glyph. The proposed 0013 is a hypothetical correction.'}</p><p>{fa ? 'نویسه‌های منبع و مختصاتشان، متن اصلی، مقدار پیشنهادی، نویسه‌های عنوان فیزیکی، صفحه و منشأ استخراج در کنار تصمیم انسان ثبت می‌شوند.' : 'Source glyphs and their positions, original text, proposed value, physical header glyphs, page and extraction provenance sit alongside the human decision.'}</p><div className="example-actions"><a href="/demo/approved-evidence.json" download>{fa ? 'دریافت نمونه کامل JSON' : 'Download full example JSON'}</a><button onClick={copy}>{fa ? 'کپی بخش نمونه' : 'Copy excerpt'}</button><span role="status" aria-live="polite">{feedback}</span></div></div><div className="code-panel"><div className="code-caption">{fa ? 'بخشی از شواهد تأییدشده' : 'Approved evidence excerpt'}</div><Code text={excerpt}/></div></section>
    <section><h2>{fa ? 'چرا اهمیت دارد؟' : 'Why it matters'}</h2><p>{fa ? 'صفرهای ابتدایی و ارقام فارسی و انگلیسی بخشی از متن هستند. مکان فیزیکی و عنوان ستون به بازبین کمک می‌کنند منبع را در گزارش‌ها، پژوهش و امور مالی بررسی کند.' : 'Leading zeros and Persian or English numerals are part of the text. Physical positions and column headers help a reviewer check the source in reports, research and finance.'}</p></section>
    <section><h2>{fa ? 'روش کار' : 'How it works'}</h2><ol className="workflow-steps">{(fa ? ['یک PDF دیجیتال پشتیبانی‌شده بارگذاری کنید یا نمونه ساختگی را باز کنید.', 'نویسه‌ها را انتخاب و یک گروه پیشنهاد کنید؛ عنوان فیزیکی را پیوند دهید.', 'منبع و مقدار پیشنهادی را بررسی و صریحاً تأیید کنید، سپس خروجی بگیرید.', 'برای ادامه، نشست را ذخیره و با همان PDF بازیابی کنید؛ تأیید مجدد لازم است.'] : ['Upload a supported digital PDF or open the bundled synthetic sample.', 'Select glyphs and propose a group, then link the physical header.', 'Inspect the source and proposed value, explicitly confirm and export.', 'Save a session to resume with the same PDF; approval must be confirmed again.']).map(s => <li key={s}>{s}</li>)}</ol></section>
    <section className="faq"><h2>{fa ? 'پرسش‌های متداول' : 'Frequently asked questions'}</h2>{questions.map(([q,a]) => <details key={q}><summary>{q}</summary><p>{a}</p></details>)}</section>
    <footer className="site-footer"><a href="https://github.com/parich9bd/RTL-Evidence-Lab-PDF#readme">{fa ? 'راهنمای پروژه در GitHub' : 'GitHub README'}</a><a href="https://github.com/parich9bd/RTL-Evidence-Lab-PDF/blob/feature/premium-evidence-ui/docs/phase093-case-study.md">{fa ? 'مطالعه موردی' : 'Case study'}</a></footer>
  </div>;
}
