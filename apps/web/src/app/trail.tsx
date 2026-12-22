import {
  FileText,
  Landmark,
  ScanSearch,
  CircleCheck,
  Building2,
} from "lucide-react";
export function Trail() {
  return (
    <div
      className="trail"
      role="img"
      aria-label="An invoice and bank entry connect to a business. A partial payment needs review."
    >
      <svg viewBox="0 0 540 220" preserveAspectRatio="none" aria-hidden="true">
        <defs>
          <pattern
            id="dots"
            width="17"
            height="17"
            patternUnits="userSpaceOnUse"
          >
            <circle cx="2" cy="2" r="1" fill="#b2eade" opacity=".23" />
          </pattern>
        </defs>
        <rect width="540" height="220" fill="url(#dots)" />
        {[
          "M120 48 H167 Q190 48 190 72 V90 Q190 110 210 110 H270",
          "M120 172 H167 Q190 172 190 149 V130 Q190 110 210 110 H270",
          "M270 110 H434",
        ].map((d) => (
          <path
            key={d}
            d={d}
            fill="none"
            stroke="#70d9bc"
            strokeWidth="1.5"
            strokeDasharray="5 4"
          />
        ))}
        <circle cx="190" cy="110" r="4" fill="#94fbd0" />
      </svg>
      <div>
        <FileText />
        Invoice
      </div>
      <div>
        <Landmark />
        Bank entry
      </div>
      <div>
        <Building2 />
        <CircleCheck size={16} />
      </div>
      <div>
        <ScanSearch />
        Partial payment<small>Review balance</small>
      </div>
    </div>
  );
}
