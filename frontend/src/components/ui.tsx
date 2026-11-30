/** Small building blocks shared by every page. */
import { useCallback, useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';

import { round } from '../utils/format';

/**
 * Loads data when the page opens and whenever `deps` change; `reload()` loads it again (and
 * resolves when done). Answers to an older request are ignored.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function useLoad<T>(load: () => Promise<T>, deps: unknown[] = []) {
  const [state, setState] = useState<{ data: T | null; error: string | null; loading: boolean }>({
    data: null,
    error: null,
    loading: true,
  });
  const key = JSON.stringify(deps);
  const loadRef = useRef(load);
  useEffect(() => {
    loadRef.current = load;
  });

  useEffect(() => {
    let current = true;
    loadRef.current().then(
      (data) => current && setState({ data, error: null, loading: false }),
      (err: unknown) =>
        current &&
        setState((s) => ({
          ...s,
          error: err instanceof Error ? err.message : 'Something went wrong.',
          loading: false,
        })),
    );
    return () => {
      current = false;
    };
  }, [key]);

  const reload = useCallback(async () => {
    try {
      const data = await loadRef.current();
      setState({ data, error: null, loading: false });
    } catch (err) {
      setState((s) => ({
        ...s,
        error: err instanceof Error ? err.message : 'Something went wrong.',
        loading: false,
      }));
    }
  }, []);

  const setData = useCallback((data: T) => setState((s) => ({ ...s, data })), []);
  return { ...state, setData, reload };
}

export function Loading({ label = 'Loading…' }: { label?: string }) {
  return <p className="muted">{label}</p>;
}

export function ErrorMessage({ error }: { error: string | null }) {
  if (!error) return null;
  return (
    <p className="status error" role="alert">
      {error}
    </p>
  );
}

export function ProgressBar({ value, max }: { value: number; max: number | null }) {
  const percent = max ? Math.min(100, (value / max) * 100) : 0;
  const over = max !== null && max > 0 && value > max * 1.05;
  return (
    <div
      className={`bar${over ? ' over' : ''}`}
      role="progressbar"
      aria-valuenow={Math.round(percent)}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <span style={{ width: `${percent}%` }} />
    </div>
  );
}

export function Macros({
  macros,
}: {
  macros: { calories_kcal: number; protein_g: number; carbs_g: number; fat_g: number };
}) {
  return (
    <span className="macro">
      <b>{round(macros.calories_kcal)}</b> kcal · P {round(macros.protein_g)} g · C{' '}
      {round(macros.carbs_g)} g · F {round(macros.fat_g)} g
    </span>
  );
}

export function Modal({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div
        className="card modal"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="row between">
          <h2 style={{ margin: 0 }}>{title}</h2>
          <button type="button" className="ghost" onClick={onClose} aria-label="Close">
            ✕
          </button>
        </div>
        <div style={{ marginTop: '1rem' }}>{children}</div>
      </div>
    </div>
  );
}
