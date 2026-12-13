interface BrandLogoProps {
  size?: number;
  className?: string;
}

export function BrandLogo({ size = 36, className = "" }: BrandLogoProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-label="Talent Market Scout logo"
    >
      <defs>
        <linearGradient id="tms-logo-bg" x1="6" y1="4" x2="58" y2="60" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#0F2038" />
          <stop offset="100%" stopColor="#0A1628" />
        </linearGradient>
        <linearGradient id="tms-logo-bar" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#60A5FA" />
          <stop offset="100%" stopColor="#1D4ED8" />
        </linearGradient>
      </defs>

      <rect x="2" y="2" width="60" height="60" rx="14" fill="url(#tms-logo-bg)" />
      <rect x="2.75" y="2.75" width="58.5" height="58.5" rx="13.25" stroke="#243F66" strokeWidth="1.5" />

      <circle cx="32" cy="34" r="20" stroke="#1E3A5F" strokeWidth="1.25" strokeDasharray="4 4" />
      <path d="M16 44C21.5 34 30 27 45 20" stroke="#243F66" strokeWidth="1.25" strokeLinecap="round" />

      <rect x="14" y="36" width="6" height="12" rx="1.75" fill="#2563EB" fillOpacity="0.7" />
      <rect x="23" y="29" width="6" height="19" rx="1.75" fill="#3B82F6" fillOpacity="0.88" />
      <rect x="32" y="22" width="6" height="26" rx="1.75" fill="url(#tms-logo-bar)" />

      <path
        d="M15 33L25.5 24.5L34.5 27.5L46 16"
        stroke="#DBEAFE"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path
        d="M38.5 15.5H46.5V23.5"
        stroke="#60A5FA"
        strokeWidth="2.4"
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      <circle cx="46" cy="16" r="5.5" stroke="#3B82F6" strokeOpacity="0.45" strokeWidth="1.5" />
      <circle cx="46" cy="16" r="2.75" fill="#EFF6FF" />
    </svg>
  );
}
