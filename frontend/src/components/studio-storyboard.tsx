import { cn } from "@/lib/utils";

/** A quiet, decorative illustration of a recording becoming three edited clips. */
export function StudioStoryboard({ className }: { className?: string }) {
  return <svg viewBox="0 0 640 400" fill="none" aria-hidden="true" className={cn("w-full", className)}>
    <rect x="24" y="24" width="592" height="352" rx="24" fill="#202720" />
    <path d="M24 88H616" stroke="#414a40" />
    <rect x="48" y="48" width="24" height="16" rx="4" fill="#c6f35b" />
    <path d="M88 56H210M480 56H590" stroke="#75816f" strokeWidth="6" strokeLinecap="round" />
    <rect x="48" y="112" width="322" height="144" rx="12" fill="#303b2e" />
    <path d="M64 202L123 145L179 194L221 158L283 220L328 177L354 204V240H64Z" fill="#71875a" />
    <circle cx="309" cy="144" r="17" fill="#c6f35b" />
    <rect x="394" y="112" width="198" height="214" rx="12" fill="#dce5d2" />
    <rect x="410" y="128" width="166" height="134" rx="7" fill="#a6b88f" />
    <path d="M410 227L461 164L504 213L542 182L576 228V262H410Z" fill="#506443" />
    <path d="M432 284H553M449 301H535" stroke="#303b2e" strokeWidth="7" strokeLinecap="round" />
    <path d="M48 279H370M48 307H370M48 335H370" stroke="#414a40" />
    <rect x="48" y="272" width="102" height="14" rx="4" fill="#c6f35b" />
    <rect x="159" y="272" width="116" height="14" rx="4" fill="#8caa63" />
    <rect x="284" y="272" width="86" height="14" rx="4" fill="#c6f35b" />
    <rect x="48" y="300" width="227" height="14" rx="4" fill="#71875a" />
    <rect x="159" y="328" width="211" height="14" rx="4" fill="#dce5d2" />
    <path d="M218 265V350" stroke="#f4f5ed" strokeWidth="2" />
  </svg>;
}
