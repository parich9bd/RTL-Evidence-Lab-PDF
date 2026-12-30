import { test, expect } from '@playwright/test';
import { makeSession, restoreSession, withEvent, type Evidence, type Group } from '../app/session';

const hash = 'a'.repeat(64);
const glyph = (index: number) => ({ id: `${hash}:1:glyph:${index}`, text: String(index), bbox: [index, 0, index + 1, 1] as [number, number, number, number], provenance: { engine: 'pdfplumber', object_index: index } });
const page: Evidence = { document_id: hash, page: 1, width: 10, height: 10, coordinate_system: 'points from top-left', glyphs: [glyph(0), glyph(1), glyph(2)] };
const base: Group = withEvent({ id: '12345678-1234-4123-8123-123456789abc', page: 1, glyphs: [glyph(0), glyph(1)], original: '01', value: 'corrected', header: [glyph(2)], assertions: true, decision: 'approved', history: [], imported: false }, 'accepted');
const session = () => structuredClone(makeSession(hash, 1, [base]));
const load = async () => page;

test('session round trip uses fresh glyphs and downgrades approvals', async () => {
  const restored = await restoreSession(session(), hash, 1, load);
  expect(restored[0].glyphs[0]).toBe(page.glyphs[0]);
  expect(restored[0]).toMatchObject({ original: '01', value: 'corrected', decision: 'unreviewed', assertions: false, imported: true });
  expect(restored[0].history.some(h => h.action === 'imported_snapshot' && h.decision === 'approved')).toBeTruthy();
  const again = await restoreSession(makeSession(hash, 1, restored), hash, 1, load);
  expect(again[0].decision).toBe('unreviewed');
});

test('rejects invalid schema, source, pages and duplicate groups', async () => {
  const badVersion = session(); badVersion.version = 2;
  await expect(restoreSession(badVersion, hash, 1, load)).rejects.toThrow();
  await expect(restoreSession(session(), 'b'.repeat(64), 1, load)).rejects.toThrow(/SHA-256/);
  const badPage = session(); badPage.groups[0].page = 2;
  await expect(restoreSession(badPage, hash, 1, load)).rejects.toThrow(/page/i);
  const duplicates = session(); duplicates.groups.push(structuredClone(duplicates.groups[0]));
  await expect(restoreSession(duplicates, hash, 1, load)).rejects.toThrow(/duplicate group/i);
  await expect(restoreSession(session(), hash, 1, async () => { throw new Error('Unsupported page'); })).rejects.toThrow(/Unsupported/);
});

test('rejects tampered, stale, reordered or duplicate original evidence', async () => {
  const mutations: ((s: ReturnType<typeof session>) => void)[] = [
    s => { s.groups[0].glyphs[0].text = 'x'; },
    s => { s.groups[0].glyphs[0].bbox[0] = 123; },
    s => { s.groups[0].glyphs[0].id = `${hash}:1:glyph:99`; },
    s => { s.groups[0].glyphs[1] = structuredClone(s.groups[0].glyphs[0]); },
    s => { s.groups[0].glyphs.reverse(); s.groups[0].original = '10'; },
    s => { s.groups[0].original = 'edited'; },
    s => { s.groups[0].history[0].header_ids = ['stale']; },
  ];
  for (const mutate of mutations) { const data = session(); mutate(data); await expect(restoreSession(data, hash, 1, load)).rejects.toThrow(); }
});
