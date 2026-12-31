import nextVitals from 'eslint-config-next/core-web-vitals';
import nextTypescript from 'eslint-config-next/typescript';

const config = [
  { ignores: ['.next/**', '.next-*/**', 'node_modules/**', 'public/pdf.worker.min.mjs', 'next-env.d.ts'] },
  ...nextVitals,
  ...nextTypescript,
  // Preserve the previous lint baseline while existing effect state resets are reviewed separately.
  { rules: { 'react-hooks/set-state-in-effect': 'off' } },
];

export default config;
