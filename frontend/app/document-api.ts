export const api = () => `http://${window.location.hostname === 'localhost' ? 'localhost' : '127.0.0.1'}:${process.env.NEXT_PUBLIC_API_PORT || '8000'}`;
export type DocumentRecord = { id: string; filename: string; source_sha256: string; page_count: number; updated_at: string; session?: unknown };
export async function documentRequest(path: string, init: RequestInit = {}) {
  const response = await fetch(`${api()}/api/documents${path}`, { ...init, credentials: 'include', cache: 'no-store' });
  if (!response.ok) throw new Error(response.status === 401 ? 'SESSION_EXPIRED' : response.status === 409 ? 'DUPLICATE' : `HTTP ${response.status}`);
  return response;
}
export const uploadDocument = (file: File) => documentRequest('', { method: 'POST', headers: { 'Content-Type': 'application/pdf', 'X-Filename-Encoded': encodeURIComponent(file.name) }, body: file });
