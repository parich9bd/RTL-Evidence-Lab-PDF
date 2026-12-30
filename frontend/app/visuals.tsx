import type { SVGProps } from 'react';

export function Mark() {
  return <svg viewBox="0 0 42 42" fill="none" aria-hidden="true" className="brand-mark"><path d="M7 3h19l9 9v27H7z" fill="#C62828"/><path d="M26 3v9h9" fill="#fff" fillOpacity=".3"/><path d="M13 17h15M13 22h9M13 27h6" stroke="white" strokeWidth="2"/><path d="m22 30 3 3 6-7" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"/></svg>;
}

type IconName = 'arrow' | 'upload' | 'file' | 'check' | 'link' | 'file-code' | 'github' | 'download' | 'restore' | 'eye' | 'close';
const paths: Record<IconName, React.ReactNode> = {
  arrow: <><path d="M4 10h12M11 5l5 5-5 5"/></>,
  upload: <><path d="M10 13V3m-4 4 4-4 4 4"/><path d="M3 13v3a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3"/></>,
  file: <><path d="M5 2.5h7l4 4V17.5H5z"/><path d="M12 2.5v4h4M8 11h5M8 14h5"/></>,
  check: <><circle cx="10" cy="10" r="7.5"/><path d="m6.8 10 2.2 2.3 4.5-4.7"/></>,
  link: <><path d="m8 12 4-4M7.5 7.5l-1 1a3 3 0 0 0 4.2 4.2l1-1M12.5 12.5l1-1a3 3 0 0 0-4.2-4.2l-1 1"/></>,
  'file-code': <><path d="M5 2.5h7l4 4v11H5z"/><path d="M12 2.5v4h4M9 9l-1 1.5 1 1.5m3-3 1 1.5-1 1.5"/></>,
  github: <path fill="currentColor" stroke="none" transform="scale(.833333)" d="M12 .297a12 12 0 0 0-3.794 23.385c.6.111.82-.261.82-.577v-2.234c-3.338.726-4.042-1.416-4.042-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.09-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.108-.776.418-1.305.762-1.605-2.665-.304-5.467-1.332-5.467-5.931 0-1.31.469-2.381 1.236-3.221-.124-.303-.536-1.524.117-3.176 0 0 1.008-.322 3.301 1.23a11.5 11.5 0 0 1 6.01 0c2.291-1.552 3.297-1.23 3.297-1.23.655 1.652.243 2.873.12 3.176.77.84 1.235 1.911 1.235 3.221 0 4.61-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.294c0 .319.216.694.825.576A12.001 12.001 0 0 0 12 .297"/>,
  download: <><path d="M10 3v10m-4-4 4 4 4-4"/><path d="M3 14v3h14v-3"/></>,
  restore: <><path d="M3 9a7 7 0 1 1 2.2 5.2M3 4v5h5"/></>,
  eye: <><path d="M2 10s3-5 8-5 8 5 8 5-3 5-8 5-8-5-8-5Z"/><circle cx="10" cy="10" r="2"/></>,
  close: <path d="M5 5l10 10M15 5 5 15"/>,
};
export function Icon({ name, ...props }: { name: IconName } & SVGProps<SVGSVGElement>) { return <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="icon" {...props}>{paths[name]}</svg>; }

