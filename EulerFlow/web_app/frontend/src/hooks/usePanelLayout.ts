import { useCallback, useState } from 'react';

const STORAGE_KEY = 'euler-open-panels';

export interface PanelLayout {
  open: Set<string>;
  isOpen: (id: string) => boolean;
  toggle: (id: string) => void;
  openPanel: (id: string) => void;
  closePanel: (id: string) => void;
}

/** Track which panels are open, persisted across reloads. */
export function usePanelLayout(defaultOpen: string[]): PanelLayout {
  const [open, setOpen] = useState<Set<string>>(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) return new Set<string>(JSON.parse(raw));
    } catch {
      /* ignore */
    }
    return new Set(defaultOpen);
  });

  const persist = (next: Set<string>) => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify([...next]));
    } catch {
      /* ignore */
    }
    return next;
  };

  const toggle = useCallback((id: string) => {
    setOpen((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return persist(next);
    });
  }, []);

  const openPanel = useCallback((id: string) => {
    setOpen((prev) => (prev.has(id) ? prev : persist(new Set(prev).add(id))));
  }, []);

  const closePanel = useCallback((id: string) => {
    setOpen((prev) => {
      if (!prev.has(id)) return prev;
      const next = new Set(prev);
      next.delete(id);
      return persist(next);
    });
  }, []);

  const isOpen = useCallback((id: string) => open.has(id), [open]);

  return { open, isOpen, toggle, openPanel, closePanel };
}
