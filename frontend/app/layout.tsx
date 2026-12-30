import './globals.css';
import type { Metadata } from 'next';
export const metadata: Metadata = {
  title: 'RTL Evidence Lab | Review PDF Tables & Export Approved Evidence',
  description: 'Review numbers and their source headers in Persian and English digital PDFs, then export manually approved evidence as JSON.',
  openGraph: { title: 'RTL Evidence Lab | PDF evidence review', description: 'Inspect digital PDF tables, link source headers and export manually reviewed evidence.', images: [{ url: '/preview-workspace.png', alt: 'Synthetic PDF evidence review workspace' }] },
  twitter: { card: 'summary_large_image', title: 'RTL Evidence Lab | PDF evidence review', description: 'Inspect digital PDF tables and export manually reviewed evidence.', images: ['/preview-workspace.png'] },
  icons: { icon: [{ url: '/icon.svg', type: 'image/svg+xml' }, { url: '/app-icon.png', sizes: '512x512', type: 'image/png' }], apple: '/apple-touch-icon.png' },
};
export default function Layout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
