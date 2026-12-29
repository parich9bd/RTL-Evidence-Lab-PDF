import { test, expect } from '@playwright/test';
import { exportData, reviewedCsv, type Page, type Reviews } from '../app/review';

test('export gate excludes approved mixed and scanned records', () => {
  const cell = (id: string) => ({ id, value: '001', header: 'Code', status: 'assigned' as const, bbox: [1, 2, 3, 4] as [number, number, number, number] });
  const pages: Page[] = [
    { index: 0, width: 10, height: 10, source: 'digital', cells: [cell('digital')] },
    { index: 1, width: 10, height: 10, source: 'mixed', cells: [cell('mixed')] },
    { index: 2, width: 10, height: 10, source: 'scanned', cells: [cell('scanned')] },
  ];
  const reviews: Reviews = Object.fromEntries(pages.map(page => [page.cells[0].id, { decision: 'approved', proposedValue: '=1+1', proposedHeader: 'Code' }]));
  const data = exportData('doc', pages, reviews);
  expect(data.audit.cells).toHaveLength(3);
  expect(data.reviewed.cells.map(record => record.id)).toEqual(['digital']);
  const csv = reviewedCsv(data.audit.cells);
  expect(csv).toContain('"\'=1+1"');
  expect(csv).not.toContain('mixed');
  expect(csv).not.toContain('scanned');
});
