import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import type { ThemeMode } from '@/types';

export type ToastTone = 'info' | 'success' | 'warning' | 'danger';

export interface ToastItem {
  id: string;
  title: string;
  description?: string;
  tone: ToastTone;
  durationMs: number;
}

export interface PlayerSeekRequest {
  videoId: string | null;
  seconds: number;
  nonce: number;
}

interface UiState {
  theme: ThemeMode;
  navSidebarCollapsed: boolean;
  lessonSidebarCollapsed: boolean;
  seekRequest: PlayerSeekRequest | null;
  toasts: ToastItem[];
  setTheme: (theme: ThemeMode) => void;
  toggleNavSidebar: () => void;
  setNavSidebarCollapsed: (collapsed: boolean) => void;
  toggleLessonSidebar: () => void;
  setLessonSidebarCollapsed: (collapsed: boolean) => void;
  requestSeek: (seconds: number, videoId?: string | null) => void;
  clearSeekRequest: () => void;
  pushToast: (toast: Omit<ToastItem, 'id' | 'durationMs' | 'tone'> & { tone?: ToastTone; durationMs?: number }) => string;
  dismissToast: (id: string) => void;
  clearToasts: () => void;
}

export function applyThemeToDocument(theme: ThemeMode): void {
  if (typeof document === 'undefined' || typeof window === 'undefined') return;
  const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
  const isLight = theme === 'light' || (theme === 'system' && !prefersDark);
  document.documentElement.classList.toggle('light', isLight);
  document.documentElement.classList.toggle('dark', !isLight);
}

let toastSeq = 0;

export const useUiStore = create<UiState>()(
  persist(
    (set, get) => ({
      theme: 'system',
      navSidebarCollapsed: false,
      lessonSidebarCollapsed: false,
      seekRequest: null,
      toasts: [],

      setTheme: (theme) => {
        applyThemeToDocument(theme);
        set({ theme });
      },

      toggleNavSidebar: () =>
        set((state) => ({ navSidebarCollapsed: !state.navSidebarCollapsed })),

      setNavSidebarCollapsed: (collapsed) => set({ navSidebarCollapsed: collapsed }),

      toggleLessonSidebar: () =>
        set((state) => ({ lessonSidebarCollapsed: !state.lessonSidebarCollapsed })),

      setLessonSidebarCollapsed: (collapsed) => set({ lessonSidebarCollapsed: collapsed }),

      requestSeek: (seconds, videoId = null) =>
        set({
          seekRequest: {
            videoId,
            seconds: Math.max(0, Math.floor(seconds)),
            nonce: Date.now() + Math.random(),
          },
        }),

      clearSeekRequest: () => set({ seekRequest: null }),

      pushToast: ({ title, description, tone = 'info', durationMs = 4500 }) => {
        toastSeq += 1;
        const id = `toast-${Date.now()}-${toastSeq}`;
        const next: ToastItem = { id, title, description, tone, durationMs };
        set((state) => ({ toasts: [...state.toasts.slice(-4), next] }));
        if (durationMs > 0 && typeof window !== 'undefined') {
          window.setTimeout(() => {
            if (get().toasts.some((t) => t.id === id)) {
              get().dismissToast(id);
            }
          }, durationMs);
        }
        return id;
      },

      dismissToast: (id) =>
        set((state) => ({ toasts: state.toasts.filter((t) => t.id !== id) })),

      clearToasts: () => set({ toasts: [] }),
    }),
    {
      name: 'learnloop-ui',
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        theme: state.theme,
        navSidebarCollapsed: state.navSidebarCollapsed,
        lessonSidebarCollapsed: state.lessonSidebarCollapsed,
      }),
      onRehydrateStorage: () => (state) => {
        if (state) {
          applyThemeToDocument(state.theme);
        }
      },
    },
  ),
);
