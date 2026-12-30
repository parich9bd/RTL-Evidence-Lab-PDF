import type { SVGProps } from 'react';

export function Mark() {
  return <svg viewBox="0 0 42 42" fill="none" aria-hidden="true" className="brand-mark"><rect width="42" height="42" rx="13" fill="#252925"/><path d="M11 12h15.5a4 4 0 0 1 4 4v13H15a4 4 0 0 1-4-4V12Z" fill="#F7F1E5"/><path d="M16 17h10M16 21h7" stroke="#565D53" strokeWidth="1.5" strokeLinecap="round"/><rect x="19.5" y="23.5" width="13" height="8" rx="2" fill="#D96C42" stroke="#252925" strokeWidth="1.5"/><path d="M22 27.5h8" stroke="#FFF8EC" strokeWidth="1.3" strokeLinecap="round"/></svg>;
}

type IconName = 'arrow' | 'upload' | 'spark' | 'file' | 'check' | 'link' | 'download' | 'restore' | 'eye' | 'close';
const paths: Record<IconName, React.ReactNode> = {
  arrow: <><path d="M4 10h12M11 5l5 5-5 5"/></>,
  upload: <><path d="M10 13V3m-4 4 4-4 4 4"/><path d="M3 13v3a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-3"/></>,
  spark: <><path d="m10 2 1.5 4.5L16 8l-4.5 1.5L10 14 8.5 9.5 4 8l4.5-1.5L10 2Z"/><path d="m16 13 .7 2.3L19 16l-2.3.7L16 19l-.7-2.3L13 16l2.3-.7L16 13Z"/></>,
  file: <><path d="M5 2.5h7l4 4V17.5H5z"/><path d="M12 2.5v4h4M8 11h5M8 14h5"/></>,
  check: <><circle cx="10" cy="10" r="7.5"/><path d="m6.8 10 2.2 2.3 4.5-4.7"/></>,
  link: <><path d="m8 12 4-4M7.5 7.5l-1 1a3 3 0 0 0 4.2 4.2l1-1M12.5 12.5l1-1a3 3 0 0 0-4.2-4.2l-1 1"/></>,
  download: <><path d="M10 3v10m-4-4 4 4 4-4"/><path d="M3 14v3h14v-3"/></>,
  restore: <><path d="M3 9a7 7 0 1 1 2.2 5.2M3 4v5h5"/></>,
  eye: <><path d="M2 10s3-5 8-5 8 5 8 5-3 5-8 5-8-5-8-5Z"/><circle cx="10" cy="10" r="2"/></>,
  close: <path d="M5 5l10 10M15 5 5 15"/>,
};
export function Icon({ name, ...props }: { name: IconName } & SVGProps<SVGSVGElement>) { return <svg viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="icon" {...props}>{paths[name]}</svg>; }

/** Original vector illustration: it depicts a concept, not real extraction. */
export function HeroArt() {
  return <svg className="hero-art" direction="ltr" viewBox="0 0 590 490" fill="none" role="img" aria-label="Illustration of paper evidence and structured data">
    <defs><linearGradient id="paper" x1="100" y1="20" x2="400" y2="450" gradientUnits="userSpaceOnUse"><stop stopColor="#FFFCF5"/><stop offset="1" stopColor="#E6DAC9"/></linearGradient><linearGradient id="orange" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#F9A271"/><stop offset="1" stopColor="#C85A35"/></linearGradient><filter id="shadow" x="-40%" y="-40%" width="190%" height="200%"><feGaussianBlur in="SourceAlpha" stdDeviation="13"/><feOffset dy="16"/><feComponentTransfer><feFuncA type="linear" slope=".16"/></feComponentTransfer><feMerge><feMergeNode/><feMergeNode in="SourceGraphic"/></feMerge></filter></defs>
    <ellipse cx="306" cy="400" rx="210" ry="41" fill="#B8A894" opacity=".17"/>
    <g className="art-back" filter="url(#shadow)" transform="rotate(-10 260 235)"><rect x="122" y="58" width="278" height="330" rx="15" fill="#D4DED5"/><rect x="122" y="58" width="278" height="330" rx="15" stroke="#AFBFB3"/></g>
    <g className="art-paper" filter="url(#shadow)" transform="rotate(5 267 218)"><rect x="138" y="42" width="280" height="337" rx="15" fill="url(#paper)"/><rect x="138.5" y="42.5" width="279" height="336" rx="14.5" stroke="#D4C8B9"/><rect x="163" y="68" width="61" height="18" rx="7" fill="#E7EBDF"/><text x="175" y="81" fontSize="9" fontFamily="sans-serif" fontWeight="700" fill="#46675B">SOURCE</text><path d="M164 109h141M164 120h200M164 131h172" stroke="#C6BDAF" strokeWidth="5" strokeLinecap="round"/><path d="M162 169h226M162 210h226M162 252h226M162 294h226M162 169v125M282 169v125M388 169v125" stroke="#D8D0C2"/><text x="176" y="195" fontSize="12" fontFamily="sans-serif" fill="#526159">Count A</text><text x="300" y="195" fontSize="12" fontFamily="sans-serif" fill="#526159">Count B</text><rect x="169" y="222" width="59" height="24" rx="5" fill="#F4C8A6"/><text x="177" y="239" fontSize="16" fontFamily="monospace" fontWeight="700" fill="#9A472F">0012</text><text x="300" y="239" fontSize="16" fontFamily="monospace" fill="#555A50">0034</text><path d="M176 275h37M300 275h37" stroke="#C8BFB1" strokeWidth="5" strokeLinecap="round"/></g>
    <g className="art-lens" filter="url(#shadow)"><circle cx="169" cy="297" r="48" fill="#F9F4E9" stroke="#314C43" strokeWidth="12"/><circle cx="169" cy="297" r="35" fill="#E5EFE7" fillOpacity=".8"/><path d="m136 332-31 34" stroke="#314C43" strokeWidth="18" strokeLinecap="round"/><path d="m136 332-31 34" stroke="#6F887B" strokeWidth="8" strokeLinecap="round"/><text x="143" y="305" fontSize="21" fontFamily="monospace" fontWeight="700" fill="#925038">0012</text></g>
    <g className="art-json" filter="url(#shadow)"><rect x="341" y="254" width="195" height="132" rx="16" fill="#283C34"/><rect x="351" y="264" width="175" height="112" rx="10" stroke="#6E8575"/><circle cx="369" cy="280" r="3" fill="#E28C61"/><circle cx="380" cy="280" r="3" fill="#E7CDA8"/><circle cx="391" cy="280" r="3" fill="#91B2A1"/><text x="366" y="306" fontSize="12" fontFamily="monospace" fill="#F4EFE2">{'{'}</text><text x="381" y="324" fontSize="11" fontFamily="monospace" fill="#AFCBB7">value<tspan fill="#F6EDE0">: </tspan><tspan fill="#F3A379">0012</tspan></text><text x="381" y="342" fontSize="11" fontFamily="monospace" fill="#AFCBB7">header<tspan fill="#F6EDE0">: </tspan><tspan fill="#F3A379">A</tspan></text><text x="366" y="359" fontSize="12" fontFamily="monospace" fill="#F4EFE2">{'}'}</text></g>
    <g className="art-glyph" filter="url(#shadow)"><rect x="387" y="79" width="102" height="69" rx="16" fill="#E88B5F"/><rect x="390" y="82" width="96" height="63" rx="13" stroke="#F9B792"/><text x="402" y="122" fontSize="23" fontFamily="monospace" fontWeight="700" fill="#FFF8EE">0012</text></g>
    <circle cx="451" cy="208" r="6" fill="#D2754D"/><circle cx="481" cy="189" r="3" fill="#A0B4A0"/><path d="M471 223h18M480 214v18" stroke="#C8A88D" strokeWidth="2" strokeLinecap="round"/>
  </svg>;
}
