/** Portable review data is untrusted. Geometry is always replaced with freshly extracted glyphs. */
export type Glyph = { id: string; text: string; bbox: [number, number, number, number]; provenance: { engine: string; object_index: number } };
export type Evidence = { document_id: string; page: number; width: number; height: number; coordinate_system: string; glyphs: Glyph[] };
export type Decision = 'unreviewed' | 'approved' | 'rejected';
export type Action = 'proposed' | 'edited' | 'linked_header' | 'asserted' | 'accepted' | 'rejected' | 'restored' | 'imported_snapshot';
export type History = { at: string; action: Action; decision: Decision; value: string; header_ids: string[]; assertions: boolean };
export type Group = { id: string; page: number; glyphs: Glyph[]; original: string; value: string; header: Glyph[]; assertions: boolean; decision: Decision; history: History[]; imported: boolean };
export const MAX_SESSION_BYTES = 2 * 1024 * 1024;
export const MAX_GROUPS = 500;
export const MAX_GLYPHS = 1000;
const MAX_HISTORY = 200;
export const MAX_TEXT = 10000;
const actions: Action[] = ['proposed', 'edited', 'linked_header', 'asserted', 'accepted', 'rejected', 'restored', 'imported_snapshot'];
const decisions: Decision[] = ['unreviewed', 'approved', 'rejected'];
const invalid = (reason: string): never => { throw new Error(reason); };
function object(value: unknown): Record<string, unknown> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return invalid('Expected an object');
  return value as Record<string, unknown>;
}
function keys(value: Record<string, unknown>, expected: string[]) {
  if (Object.keys(value).sort().join('|') !== expected.slice().sort().join('|')) invalid('Unexpected or missing fields');
}
function str(value: unknown, limit = MAX_TEXT): string {
  if (typeof value !== 'string' || value.length > limit) return invalid('Invalid text');
  return value;
}
function bool(value: unknown): boolean { if (typeof value !== 'boolean') return invalid('Invalid uncertainty'); return value; }
function decision(value: unknown): Decision { if (!decisions.includes(value as Decision)) return invalid('Invalid decision'); return value as Decision; }
function list(value: unknown, max: number): unknown[] { if (!Array.isArray(value) || value.length > max) return invalid('Invalid list size'); return value; }
function uniqueIds(value: unknown): string[] {
  const ids = list(value, MAX_GLYPHS).map(v => str(v, 160));
  if (new Set(ids).size !== ids.length) invalid('Duplicate glyph ID');
  return ids;
}
export function event(group: Group, action: Action): History {
  return { at: new Date().toISOString(), action, decision: group.decision, value: group.value, header_ids: group.header.map(g => g.id), assertions: group.assertions };
}
export function withEvent(group: Group, action: Action): Group {
  return { ...group, history: [...group.history, event(group, action)].slice(-MAX_HISTORY) };
}
export function makeSession(documentId: string, pageCount: number, groups: Group[]) {
  return { schema: 'rtl-evidence-review-session', version: 1, source_sha256: documentId, page_count: pageCount, groups: groups.map(g => ({ ...g, proposed_header: g.header.map(x => x.text).join(''), uncertainty: g.assertions && g.header.length ? 'reviewer_asserted' : 'unresolved' })) };
}

/** Validate every record first, then resolve all references against fresh API responses. */
export async function restoreSession(raw: unknown, documentId: string, pageCount: number, loadPage: (page: number) => Promise<Evidence>): Promise<Group[]> {
  const root = object(raw);
  keys(root, ['schema', 'version', 'source_sha256', 'page_count', 'groups']);
  if (root.schema !== 'rtl-evidence-review-session' || root.version !== 1) invalid('Unsupported session schema or version');
  if (root.source_sha256 !== documentId || !/^[a-f0-9]{64}$/.test(documentId)) invalid('Source PDF SHA-256 does not match');
  if (root.page_count !== pageCount) invalid('Page count does not match');
  const input = list(root.groups, MAX_GROUPS);
  const ids = new Set<string>();
  const pageCache = new Map<number, Evidence>();
  const result: Group[] = [];
  for (const item of input) {
    const record = object(item);
    keys(record, ['id', 'page', 'glyphs', 'original', 'value', 'header', 'assertions', 'decision', 'history', 'imported', 'proposed_header', 'uncertainty']);
    const id = str(record.id, 80);
    if (!/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(id) || ids.has(id)) invalid('Invalid or duplicate group ID');
    ids.add(id);
    const page = record.page;
    if (typeof page !== 'number' || !Number.isInteger(page) || page < 1 || page > pageCount) return invalid('Invalid page number');
    let source = pageCache.get(page);
    if (!source) {
      source = await loadPage(page);
      if (source.document_id !== documentId || source.page !== page || source.coordinate_system !== 'points from top-left') invalid('Fresh page evidence does not match');
      pageCache.set(page, source);
    }
    const freshById = new Map(source.glyphs.map(g => [g.id, g]));
    function resolve(value: unknown, required: boolean): Glyph[] {
      const entries = list(value, MAX_GLYPHS);
      if (required && !entries.length) invalid('Group has no glyphs');
      const seen = new Set<string>();
      const resolved = entries.map(item => {
        const candidate = object(item); keys(candidate, ['id', 'text', 'bbox', 'provenance']);
        const glyphId = str(candidate.id, 160);
        if (seen.has(glyphId)) invalid('Duplicate glyph ID');
        seen.add(glyphId);
        const fresh = freshById.get(glyphId);
        if (!fresh) return invalid('Stale or unknown glyph ID');
        const provenance = object(candidate.provenance); keys(provenance, ['engine', 'object_index']);
        if (candidate.text !== fresh.text || provenance.engine !== fresh.provenance.engine || provenance.object_index !== fresh.provenance.object_index || !Array.isArray(candidate.bbox) || candidate.bbox.length !== 4 || candidate.bbox.some((n, i) => n !== fresh.bbox[i])) invalid('Original glyph evidence does not match the PDF');
        return fresh;
      });
      if (resolved.some((g, i) => i > 0 && g.provenance.object_index <= resolved[i - 1].provenance.object_index)) invalid('Glyph order does not match the PDF source');
      return resolved;
    }
    const glyphs = resolve(record.glyphs, true);
    const header = resolve(record.header, false);
    const original = str(record.original);
    if (original !== glyphs.map(g => g.text).join('')) invalid('Original text does not match the PDF');
    const value = str(record.value);
    const assertions = bool(record.assertions);
    if (str(record.proposed_header) !== header.map(g => g.text).join('')) invalid('Proposed header does not match the linked source');
    if (record.uncertainty !== (assertions && header.length ? 'reviewer_asserted' : 'unresolved')) invalid('Invalid uncertainty state');
    const priorDecision = decision(record.decision);
    bool(record.imported);
    if (priorDecision === 'approved' && (!assertions || !header.length || !value.trim())) invalid('Invalid approved group');
    const history = list(record.history, MAX_HISTORY).map(item => {
      const h = object(item); keys(h, ['at', 'action', 'decision', 'value', 'header_ids', 'assertions']);
      const at = str(h.at, 40);
      if (!Number.isFinite(Date.parse(at)) || !actions.includes(h.action as Action)) invalid('Invalid history');
      const header_ids = uniqueIds(h.header_ids);
      if (header_ids.some(id => !freshById.has(id))) invalid('Stale history glyph ID');
      return { at, action: h.action as Action, decision: decision(h.decision), value: str(h.value), header_ids, assertions: bool(h.assertions) };
    });
    const prior: Group = { id, page, glyphs, original, value, header, assertions, decision: priorDecision, history, imported: true };
    const group = withEvent(prior, 'imported_snapshot');
    result.push(withEvent({ ...group, assertions: false, decision: priorDecision === 'rejected' ? 'rejected' : 'unreviewed' }, 'restored'));
  }
  return result;
}
