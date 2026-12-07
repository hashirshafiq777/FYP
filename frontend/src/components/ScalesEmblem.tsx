/**
 * The scales of justice, drawn in brass. Decoration only: it is hidden from
 * screen readers, and the heading beneath it carries the meaning.
 */
export default function ScalesEmblem({ size = 120 }: { size?: number }) {
  return (
    <svg
      className="scales-emblem"
      width={size}
      height={size}
      viewBox="0 0 120 120"
      fill="none"
      aria-hidden="true"
      focusable="false"
    >
      <defs>
        <linearGradient id="scales-gold" x1="20" y1="10" x2="100" y2="112" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#f3d98b" />
          <stop offset="0.45" stopColor="#d4a53c" />
          <stop offset="1" stopColor="#9a6b12" />
        </linearGradient>
        <linearGradient id="scales-pan" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#f3d98b" />
          <stop offset="1" stopColor="#b98a24" />
        </linearGradient>
      </defs>

      {/* finial, pillar and stepped base */}
      <circle cx="60" cy="13" r="5" fill="url(#scales-gold)" />
      <path d="M57.5 18h5l1.5 76h-8z" fill="url(#scales-gold)" />
      <rect x="44" y="94" width="32" height="6" rx="2" fill="url(#scales-gold)" />
      <rect x="34" y="101" width="52" height="8" rx="3" fill="url(#scales-gold)" />

      {/* beam with turned ends */}
      <path
        d="M16 31c14 0 28-5 44-5s30 5 44 5"
        stroke="url(#scales-gold)"
        strokeWidth="4.5"
        strokeLinecap="round"
      />
      <circle cx="60" cy="27" r="6.5" fill="url(#scales-gold)" />
      <circle cx="60" cy="27" r="2.4" fill="#fbf3dc" />
      <circle cx="16" cy="31" r="3.2" fill="url(#scales-gold)" />
      <circle cx="104" cy="31" r="3.2" fill="url(#scales-gold)" />

      {/* chains */}
      <g stroke="url(#scales-gold)" strokeWidth="1.6" strokeLinecap="round">
        <path d="M16 33 3.5 66M16 33l12.5 33M16 33v33" />
        <path d="M104 33 91.5 66M104 33l12.5 33M104 33v33" />
      </g>

      {/* pans */}
      <path d="M1 66h30c0 9-6.5 15-15 15S1 75 1 66z" fill="url(#scales-pan)" />
      <path d="M89 66h30c0 9-6.5 15-15 15s-15-6-15-15z" fill="url(#scales-pan)" />
      <path d="M1 66h30M89 66h30" stroke="#fbf3dc" strokeWidth="1.2" strokeLinecap="round" opacity="0.7" />
    </svg>
  );
}
