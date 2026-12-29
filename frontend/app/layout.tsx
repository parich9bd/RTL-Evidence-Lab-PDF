import './globals.css';
import type { Metadata } from 'next';
export const metadata: Metadata = { title: 'RTL Evidence Lab', description: 'Local document evidence workspace' };
export default function Layout({ children }: Readonly<{ children: React.ReactNode }>) { return <html lang="en"><body>{children}</body></html>; }
