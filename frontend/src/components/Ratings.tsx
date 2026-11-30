/**
 * Star ratings: rate any food or recipe 1-5. Automatic plans learn from them: 4-5 stars come up
 * more often, 2 rarely, 1 never (and similar foods follow the same trend).
 */
import { useCallback, useEffect, useState } from 'react';

import { ratingsApi } from '../api/endpoints';

type Target = { food_id?: number; recipe_id?: number };
const LABELS = ['', 'Never suggest this', 'Not for me', "It's OK", 'Like it', 'Love it'];

/** The user's ratings, loaded once, with a function to change one. */
// eslint-disable-next-line react-refresh/only-export-components
export function useRatings() {
  const [foods, setFoods] = useState<Record<number, number>>({});
  const [recipes, setRecipes] = useState<Record<number, number>>({});

  useEffect(() => {
    let current = true;
    ratingsApi
      .list()
      .then((rows) => {
        if (!current) return;
        setFoods(
          Object.fromEntries(rows.filter((r) => r.food_id).map((r) => [r.food_id, r.stars])),
        );
        setRecipes(
          Object.fromEntries(rows.filter((r) => r.recipe_id).map((r) => [r.recipe_id, r.stars])),
        );
      })
      .catch(() => undefined);
    return () => {
      current = false;
    };
  }, []);

  const rate = useCallback(async (target: Target, stars: number) => {
    await ratingsApi.rate(target, stars);
    if (target.food_id) setFoods((r) => ({ ...r, [target.food_id!]: stars }));
    if (target.recipe_id) setRecipes((r) => ({ ...r, [target.recipe_id!]: stars }));
  }, []);

  const starsFor = (target: Target) =>
    (target.food_id ? foods[target.food_id] : recipes[target.recipe_id ?? -1]) ?? 0;

  return { starsFor, rate };
}

export function Stars({
  value,
  onRate,
  label,
}: {
  value: number;
  onRate: (stars: number) => void;
  label: string;
}) {
  const [hover, setHover] = useState(0);
  const shown = hover || value;
  return (
    <span
      className="stars"
      role="radiogroup"
      aria-label={`Rate ${label}`}
      onMouseLeave={() => setHover(0)}
    >
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} star${n > 1 ? 's' : ''}: ${LABELS[n]}`}
          title={value === n ? 'Click again to remove your rating' : LABELS[n]}
          className={n <= shown ? 'on' : ''}
          onMouseEnter={() => setHover(n)}
          onClick={() => onRate(value === n ? 0 : n)}
        >
          ★
        </button>
      ))}
    </span>
  );
}
