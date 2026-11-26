import Image from "next/image";
import { SITE_NAME } from "@/lib/site";
import { cn } from "@/lib/utils";

export function Brand({ compact = false, className }: { compact?: boolean; className?: string }) {
  return <span className={cn("inline-flex items-center gap-2.5 font-display text-lg font-bold tracking-tight", className)}>
    <Image src="/brand-mark.svg" alt={compact ? SITE_NAME : ""} width={32} height={32} className="size-8 shrink-0" priority />
    {!compact && <span>{SITE_NAME}</span>}
  </span>;
}
