"use client";

import { create } from "zustand";

interface CurrentGenerationState {
  /** The id of the generation being actively tracked/polled, if any. */
  currentId: string | null;
  setCurrent: (id: string | null) => void;
  clear: () => void;
}

/**
 * UI-level state for "which generation is in focus". Data itself lives in
 * TanStack Query; this just tracks selection so multiple components can
 * react to the active generation.
 */
export const useGenerationStore = create<CurrentGenerationState>()((set) => ({
  currentId: null,
  setCurrent: (id) => set({ currentId: id }),
  clear: () => set({ currentId: null }),
}));
