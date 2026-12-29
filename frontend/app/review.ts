export type Cell = { id: string; value: string; header: string | null; status: 'assigned' | 'review' | 'abstain'; bbox: [number, number, number, number] };
export type Page = { index: number; width: number; height: number; source: 'digital' | 'scanned' | 'mixed'; cells: Cell[] };
export type Decision = 'unreviewed' | 'approved' | 'rejected';
export type Review = { proposedValue: string; proposedHeader: string; decision: Decision };
export type Reviews = Record<string, Review>;
export function initialReview(cell: Cell): Review { return { proposedValue: cell.value, proposedHeader: cell.header ?? '', decision: 'unreviewed' }; }
export function auditRecords(pages: Page[], reviews: Reviews) {
  return pages.flatMap(page => page.cells.map(cell => {
    const review = reviews[cell.id] ?? initialReview(cell);
    return { id: cell.id, page: page.index + 1, source: page.source, bbox: cell.bbox, original_value: cell.value, original_header: cell.header, proposed_value: review.proposedValue, proposed_header: review.proposedHeader, extractor_status: cell.status, decision: review.decision };
  }));
}
export function exportData(documentId: string, pages: Page[], reviews: Reviews) {
  const audit = auditRecords(pages, reviews);
  return { audit: { document_id: documentId, cells: audit }, reviewed: { document_id: documentId, cells: audit.filter(record => record.source === 'digital' && record.decision === 'approved') } };
}
// All fields are forced to spreadsheet text, including leading-zero strings and formulas.
function csvField(value: string | number | null): string { return `"'${String(value ?? '').replaceAll('"', '""')}"`; }
export function reviewedCsv(records: ReturnType<typeof auditRecords>): string {
  const fields = ['id', 'page', 'bbox', 'original_value', 'original_header', 'proposed_value', 'proposed_header', 'decision'] as const;
  const rows = records.filter(record => record.source === 'digital' && record.decision === 'approved');
  return [fields.join(','), ...rows.map(row => fields.map(field => csvField(field === 'bbox' ? JSON.stringify(row.bbox) : row[field])).join(','))].join('\r\n') + '\r\n';
}
