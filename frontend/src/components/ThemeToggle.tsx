import { useEffect, useState } from 'react';
import { Moon, Sun } from 'lucide-react';

type Scheme = 'light' | 'dark';

const STORAGE_KEY = 'color-scheme';

function readStoredScheme(): Scheme | null {
  try {
    const val = localStorage.getItem(STORAGE_KEY);
    return val === 'light' || val === 'dark' ? val : null;
  } catch {
    return null;
  }
}

function getSystemDark(): boolean {
  return typeof window !== 'undefined' && window.matchMedia('(prefers-color-scheme: dark)').matches;
}

function syncMeta(stored: Scheme | null): void {
  const meta = document.querySelector<HTMLMetaElement>('meta[name="color-scheme"]');
  if (meta) {
    meta.content = stored ?? 'light dark';
  }
}

/**
 * Two-state dark mode toggle following Modern Web Guidance:
 * defaults to system preference, persists literal divergence on click,
 * and removes storage entry when toggling back to match current system scheme.
 */
export function ThemeToggle() {
  const [stored, setStored] = useState<Scheme | null>(() => readStoredScheme());
  const [systemDark, setSystemDark] = useState<boolean>(() => getSystemDark());

  useEffect(() => {
    syncMeta(stored);
  }, [stored]);

  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const onSystemChange = (e: MediaQueryListEvent) => setSystemDark(e.matches);
    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY) {
        const next = readStoredScheme();
        setStored(next);
        syncMeta(next);
      }
    };

    mq.addEventListener('change', onSystemChange);
    window.addEventListener('storage', onStorage);
    return () => {
      mq.removeEventListener('change', onSystemChange);
      window.removeEventListener('storage', onStorage);
    };
  }, []);

  const effective: Scheme = stored ?? (systemDark ? 'dark' : 'light');
  const systemScheme: Scheme = systemDark ? 'dark' : 'light';

  const handleToggle = () => {
    const target: Scheme = effective === 'dark' ? 'light' : 'dark';
    const nextStored: Scheme | null = target === systemScheme ? null : target;
    try {
      if (nextStored === null) {
        localStorage.removeItem(STORAGE_KEY);
      } else {
        localStorage.setItem(STORAGE_KEY, nextStored);
      }
    } catch {
      // Proceed even if storage is unavailable
    }
    setStored(nextStored);
    syncMeta(nextStored);
  };

  const nextLabel = effective === 'dark' ? 'Switch to light theme' : 'Switch to dark theme';

  return (
    <button
      type="button"
      className="btn btn-sm"
      onClick={handleToggle}
      aria-label={nextLabel}
      aria-pressed={effective === 'dark'}
      title={nextLabel}
    >
      {effective === 'dark' ? <Sun size={15} /> : <Moon size={15} />}
      <span>{effective === 'dark' ? 'Light' : 'Dark'}</span>
    </button>
  );
}
