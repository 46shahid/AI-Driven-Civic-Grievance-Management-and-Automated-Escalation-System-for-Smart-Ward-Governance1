import React from "react";

const BLOCKS = [[0, 92], [44, 140], [88, 70], [132, 176], [176, 118], [220, 210], [264, 150], [308, 96], [352, 168], [396, 124], [440, 190], [484, 82], [528, 136]];

/** Abstract skyline and survey grid. Decorative only. */
export const CityPattern: React.FC<{ className?: string }> = ({ className }) => (
  <svg aria-hidden viewBox="0 0 572 320" preserveAspectRatio="xMidYMax slice" className={className} fill="none">
    <defs>
      <pattern id="grid" width="22" height="22" patternUnits="userSpaceOnUse"><path d="M22 0H0V22" stroke="#818cf8" strokeOpacity=".16" /></pattern>
      <linearGradient id="block" x1="0" y1="0" x2="0" y2="1"><stop stopColor="#818cf8" stopOpacity=".55" /><stop offset="1" stopColor="#4f46e5" stopOpacity=".05" /></linearGradient>
    </defs>
    <rect width="572" height="320" fill="url(#grid)" />
    {BLOCKS.map(([x, h], i) => (
      <g key={x}>
        <rect x={x + 3} y={320 - h} width="38" height={h} fill="url(#block)" stroke="#a5b4fc" strokeOpacity=".4" />
        {Array.from({ length: Math.floor(h / 22) - 1 }, (_, r) => <path key={r} d={`M${x + 10} ${320 - h + 16 + r * 22}h${i % 2 ? 24 : 9}${i % 2 ? "" : "m6 0h9"}`} stroke="#c7d2fe" strokeOpacity=".5" strokeWidth="3" />)}
      </g>
    ))}
    <path d="M0 262 C120 226 190 290 300 244 S480 210 572 236" stroke="#a5b4fc" strokeWidth="2" strokeDasharray="2 7" strokeLinecap="round" />
    {[[126, 247], [300, 244], [452, 219]].map(([x, y]) => <g key={x}><circle cx={x} cy={y} r="11" fill="#6366f1" fillOpacity=".3" /><circle cx={x} cy={y} r="4.5" fill="#e0e7ff" /></g>)}
  </svg>
);
