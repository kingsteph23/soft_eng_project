/**
 * An amount in a household measure or in grams: "1.5 × burrito" or "290 g". The backend always
 * stores grams; the chosen measure is remembered (portion_id) so it is shown the same way.
 */
import type { FoodPortion } from '../api/types';
import { num } from '../utils/format';
import { bestPortion, isMeasure } from '../utils/portions';

export function AmountInput({
  grams,
  portionId,
  portions,
  onChange,
}: {
  grams: string | number;
  portionId?: number | null;
  portions?: FoodPortion[];
  onChange: (grams: string, portionId: number | null) => void;
}) {
  const measures = (portions ?? []).filter(isMeasure);
  // portion_id null = the user chose grams; otherwise use their measure, or the best one.
  const chosen =
    measures.find((p) => p.id === portionId) ??
    (portionId === null ? null : bestPortion(measures, num(grams)));
  const count = chosen ? num(grams) / num(chosen.gram_weight) : num(grams);
  const display = String(chosen ? Math.round(count * 100) / 100 : Math.round(count));

  function commitAmount(value: string) {
    const amount = Number(value);
    if (!(amount > 0) || value === display) return;
    const nextGrams = chosen ? amount * num(chosen.gram_weight) : amount;
    onChange(nextGrams.toFixed(1), chosen?.id ?? null);
  }

  return (
    <span className="amount" key={`${chosen?.id ?? 'g'}-${display}`}>
      <input
        className="grams"
        type="number"
        min={0}
        step={chosen ? 0.25 : 5}
        defaultValue={display}
        aria-label="Amount"
        onBlur={(e) => commitAmount(e.currentTarget.value)}
        onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
      />
      <select
        value={chosen?.id ?? 'g'}
        aria-label="Unit"
        // Same amount of food, shown in the new unit.
        onChange={(e) =>
          onChange(num(grams).toFixed(1), e.target.value === 'g' ? null : Number(e.target.value))
        }
      >
        {measures.map((p) => (
          <option key={p.id} value={p.id}>
            × {p.description.replace(/^1\s+/, '')} ({Math.round(num(p.gram_weight))} g)
          </option>
        ))}
        <option value="g">g</option>
      </select>
    </span>
  );
}
