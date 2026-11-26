"use client";

import { createContext, useContext } from "react";

const LocalWorkspaceContext = createContext(false);

export function LocalWorkspaceProvider({ enabled, children }: { enabled: boolean; children: React.ReactNode }) {
  return <LocalWorkspaceContext.Provider value={enabled}>{children}</LocalWorkspaceContext.Provider>;
}

export function useLocalWorkspace() {
  return useContext(LocalWorkspaceContext);
}
