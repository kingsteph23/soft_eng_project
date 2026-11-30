/** Search the food database (USDA + your custom foods) and pick one. */
import { useEffect, useRef, useState } from 'react';

import { foodsApi } from '../api/endpoints';
import type { Food } from '../api/types';
import { round, shortName } from '../utils/format';

interface Props {
  onPick: (food: Food) => void;
  placeholder?: string;
  autoFocus?: boolean;
}

export function FoodPicker({ onPick, placeholder = 'Search foods…', autoFocus }: Props) {
  const [query, setQuery] = useState('');
  const [found, setFound] = useState<Food[]>([]);
  // Short queries show nothing (computed here, not stored, so no effect has to clear it).
  const results = query.trim().length >= 2 ? found : [];
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  // Results whose other versions are shown (versions of the same food, never merged).
  const [expanded, setExpanded] = useState<number | null>(null);
  const box = useRef<HTMLDivElement>(null);

  // Search 250 ms after the user stops typing; ignore answers to older queries.
  useEffect(() => {
    if (query.trim().length < 2) return;
    let current = true;
    const timer = window.setTimeout(() => {
      foodsApi
        .search(query.trim())
        .then((page) => {
          if (current) {
            setFound(page.results);
            setActive(0);
            setOpen(true);
          }
        })
        .catch(() => current && setFound([]));
    }, 250);
    return () => {
      current = false;
      window.clearTimeout(timer);
    };
  }, [query]);

  useEffect(() => {
    const close = (event: MouseEvent) => {
      if (box.current && !box.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, []);

  function pick(food: Food) {
    onPick(food);
    setQuery('');
    setFound([]);
    setOpen(false);
  }

  return (
    <div className="picker" ref={box}>
      <input
        type="search"
        value={query}
        placeholder={placeholder}
        autoFocus={autoFocus}
        aria-label={placeholder}
        onChange={(e) => setQuery(e.target.value)}
        onFocus={() => results.length && setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') setActive((i) => Math.min(i + 1, results.length - 1));
          else if (e.key === 'ArrowUp') setActive((i) => Math.max(i - 1, 0));
          else if (e.key === 'Enter' && results[active]) {
            e.preventDefault();
            pick(results[active]);
          } else if (e.key === 'Escape') setOpen(false);
        }}
      />
      {open && results.length > 0 && (
        <ul className="picker-results" role="listbox">
          {results.map((food, i) => (
            <li
              key={food.id}
              role="option"
              aria-selected={i === active}
              className={i === active ? 'active' : ''}
              onMouseDown={(e) => {
                e.preventDefault();
                pick(food);
              }}
            >
              <div className="name" title={food.name}>
                {shortName(food.name, 4)}
                {food.source === 'custom' && <span className="chip green"> mine</span>}
                {(food.other_versions?.length ?? 0) > 0 && (
                  <button
                    type="button"
                    className="chip"
                    style={{ marginLeft: '0.4rem', cursor: 'pointer' }}
                    onMouseDown={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      setExpanded(expanded === food.id ? null : food.id);
                    }}
                  >
                    {expanded === food.id ? 'hide' : `+${food.other_versions!.length}`} other
                    version{food.other_versions!.length > 1 ? 's' : ''}
                  </button>
                )}
              </div>
              <div className="macro">
                {round(Number(food.calories_kcal ?? 0))} kcal · P{' '}
                {round(Number(food.protein_g ?? 0))} g per 100 g · {food.category || food.brand}
              </div>
              {expanded === food.id && (
                <ul className="list" style={{ marginTop: '0.35rem' }}>
                  {food.other_versions!.map((version) => (
                    <li
                      key={version.id}
                      className="version-row clickable"
                      onMouseDown={(e) => {
                        e.preventDefault();
                        e.stopPropagation();
                        pick(version);
                      }}
                    >
                      <div>
                        <div className="small" title={version.name}>
                          {shortName(version.name, 4)}
                        </div>
                        <div className="macro">
                          {round(Number(version.calories_kcal ?? 0))} kcal · P{' '}
                          {round(Number(version.protein_g ?? 0))} g per 100 g · {version.category}
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ul>
      )}
      {open && query.trim().length >= 2 && results.length === 0 && (
        <ul className="picker-results">
          <li className="muted">No foods found.</li>
        </ul>
      )}
    </div>
  );
}
