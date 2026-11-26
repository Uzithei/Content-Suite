"use client";

import { ThemeProvider as NextThemesProvider } from "next-themes";

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  return <NextThemesProvider attribute="class" defaultTheme="dark" enableSystem={false} disableTransitionOnChange>{children}</NextThemesProvider>;
}

/** Retained for callers; public pages and the workspace now share the saved theme. */
export function useAppTheme(_active: boolean) {
  void _active;
}
