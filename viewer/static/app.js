'use strict';
const file = document.querySelector('#file');
const message = document.querySelector('#message');
const canvas = document.querySelector('#canvas');
const cellsEl = document.querySelector('#cells');
const warning = document.querySelector('#warning');
let pages = [], current = 0;

function render() {
  const page = pages[current];
  document.querySelector('#previous').disabled = current === 0;
  document.querySelector('#next').disabled = current >= pages.length - 1;
  document.querySelector('#page-number').textContent = `${current + 1} / ${pages.length}`;
  document.querySelector('#count').textContent = page.cells.length;
  warning.hidden = page.source !== 'scanned';
  canvas.replaceChildren();
  const sheet = document.createElement('div'); sheet.className = 'sheet';
  const img = document.createElement('img'); img.src = `data:image/png;base64,${page.image}`; img.alt = `Page ${current + 1} of the original PDF`;
  const highlight = document.createElement('div'); highlight.className = 'highlight'; highlight.hidden = true;
  sheet.append(img, highlight); canvas.append(sheet);
  cellsEl.replaceChildren();
  if (!page.cells.length) {
    const empty = document.createElement('p'); empty.className = 'empty';
    empty.textContent = page.source === 'scanned' ? 'No digital text detected on this page.' : 'No values detected. This layout may be unsupported.';
    cellsEl.append(empty);
  }
  page.cells.forEach((cell, index) => {
    const button = document.createElement('button'); button.className = 'cell';
    const header = document.createElement('span'); header.className = 'cell-header'; header.textContent = cell.header || 'Unassigned header';
    const value = document.createElement('span'); value.className = 'cell-value'; value.dir = 'auto'; value.textContent = cell.value;
    const status = document.createElement('span'); status.className = 'status'; status.textContent = cell.status;
    button.append(header, value, status);
    button.addEventListener('click', () => {
      cellsEl.querySelectorAll('.cell').forEach(el => {el.classList.remove('selected'); el.removeAttribute('aria-pressed');});
      button.classList.add('selected'); button.setAttribute('aria-pressed', 'true');
      const [x0, y0, x1, y1] = cell.bbox;
      Object.assign(highlight.style, {left: `${100*x0/page.width}%`, top: `${100*y0/page.height}%`, width: `${100*(x1-x0)/page.width}%`, height: `${100*(y1-y0)/page.height}%`});
      highlight.hidden = false; sheet.scrollIntoView({block:'nearest', behavior:'smooth'});
    });
    button.setAttribute('aria-label', `${cell.header || 'Unassigned header'}, ${cell.value}, ${cell.status}, value ${index+1}`);
    cellsEl.append(button);
  });
}
file.addEventListener('change', async () => {
  if (!file.files.length) return;
  const pdf = file.files[0]; message.textContent = 'Opening document…';
  document.querySelector('#filename').textContent = pdf.name;
  try {
    const response = await fetch('/api/inspect', {method:'POST', headers:{'Content-Type':'application/pdf'}, body:pdf});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Unable to open document');
    if (!data.pages.length) throw new Error('The PDF has no pages');
    pages = data.pages; current = 0; render(); message.textContent = 'Document ready';
  } catch (error) {pages = []; canvas.replaceChildren(); cellsEl.replaceChildren(); warning.hidden = true; document.querySelector('#count').textContent = '0'; document.querySelector('#page-number').textContent = '—'; document.querySelector('#previous').disabled = true; document.querySelector('#next').disabled = true; message.textContent = error.message;}
});
document.querySelector('#previous').addEventListener('click', () => {if (current > 0) {current--; render();}});
document.querySelector('#next').addEventListener('click', () => {if (current + 1 < pages.length) {current++; render();}});
