import type { SVGProps } from 'react';

export function Mark() {
  return <svg viewBox="0 0 42 42" fill="none" aria-hidden="true" className="brand-mark"><path d="M7 3h19l9 9v27H7z" fill="#C62828"/><path d="M26 3v9h9" fill="#fff" fillOpacity=".3"/><path d="M13 17h15M13 22h9M13 27h6" stroke="white" strokeWidth="2"/><path d="m22 30 3 3 6-7" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/></svg>;
}

type IconName = 'arrow' | 'upload' | 'file' | 'check' | 'link' | 'download' | 'restore' | 'eye' | 'close';
const paths: Record<IconName, React.ReactNode> = {
  arrow: <><path d="M4 10h12M11 5l5 5-5 5"/></>,
  upload: <><path d="M10 13V3m-4 4 4-4 4 4"/><path d="M3 13v3a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3"/></>,
  file: <><path d="M5 2.5h7l4 4V17.5H5z"/><path d="M12 2.5v4h4M8 11h5M8 14h5"/></>,
  check: <><circle cx="10" cy="10" r="7.5"/><path d="m6.8 10 2.2 2.3 4.5-4.7"/></>,
  link: <><path d="m8 12 4-4M7.5 7.5l-1 1a3 3 0 0 0 4.2 4.2l1-1M12.5 12.5l1-1a3 3 0 0 0-4.2-4.2l-1 1"/></>,
  download: <><path d="M10 3v10m-4-4 4 4 4-4"/><path d="M3 14v3h14v-3"/></>,
  restore: <><path d="M3 9a7 7 0 1 1 2.2 5.2M3 4v5h5"/></>,
  eye: <><path d="M2 10s3-5 8-5 8 5 8 5-3 5-8 5-8-5-8-5Z"/><circle cx="10" cy="10" r="2"/></>,
  close: <path d="M5 5l10 10M15 5 5 15"/>,
};
export function Icon({ name, ...props }: { name: IconName } & SVGProps<SVGSVGElement>) { return <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="icon" {...props}>{paths[name]}</svg>; }

