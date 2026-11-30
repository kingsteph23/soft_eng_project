/** One food's details: nutrition per 100 g, household portions, vitamins and minerals, and
 * (for USDA mixed dishes) its ingredients. Used by the food database and the meal plan (UC6). */
import { foodsApi } from '../api/endpoints';
import { itemMacros, num, round, shortName } from '../utils/format';
import { formatAmount } from '../utils/portions';
import { Stars, useRatings } from './Ratings';
import { ErrorMessage, Loading, Macros, Modal, useLoad } from './ui';

export function FoodDetails({
  id,
  grams,
  onClose,
}: {
  id: number;
  /** When shown from a meal plan: the planned amount, to show its nutrition too. */
  grams?: string;
  onClose: () => void;
}) {
  const { data: food, error, loading } = useLoad(() => foodsApi.get(id), [id]);
  const ratings = useRatings();
  return (
    <Modal title={food ? shortName(food.name, 4) : 'Food'} onClose={onClose}>
      {loading && <Loading />}
      <ErrorMessage error={error} />
      {food && (
        <div className="stack">
          <p className="muted small" style={{ margin: 0 }}>
            {food.name}
            {food.category && ` · ${food.category}`}
            {food.source === 'usda' && ` · USDA FDC ${food.fdc_id}`}
          </p>
          {grams && (
            <div className="card tight">
              <strong>In your plan: {formatAmount(num(grams), food.portions)}</strong>
              <div>
                <Macros macros={itemMacros(food, grams)} />
              </div>
            </div>
          )}
          <div className="row">
            <span className="muted small">Your rating (automatic plans learn from it):</span>
            <Stars
              value={ratings.starsFor({ food_id: food.id })}
              label={food.name}
              onRate={(stars) => void ratings.rate({ food_id: food.id }, stars)}
            />
          </div>
          <div className="card tight">
            <strong>Per 100 g</strong>
            <div>
              <Macros macros={itemMacros(food, 100)} />
            </div>
            <span className="muted small">
              Fiber {round(num(food.fiber_g), 1)} g · Sugar {round(num(food.sugar_g), 1)} g · Sodium{' '}
              {round(num(food.sodium_mg))} mg
            </span>
          </div>
          {food.portions.length > 0 && (
            <div>
              <h3>Household portions</h3>
              <table className="nutrients">
                <tbody>
                  {food.portions.map((p) => (
                    <tr key={p.id}>
                      <td>{p.description}</td>
                      <td>
                        {round(num(p.gram_weight))} g ·{' '}
                        {round(itemMacros(food, p.gram_weight).calories_kcal)} kcal
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {food.nutrients.length > 0 && (
            <div>
              <h3>Vitamins and minerals (per 100 g)</h3>
              <table className="nutrients">
                <tbody>
                  {food.nutrients.map((n) => (
                    <tr key={n.name}>
                      <td>{n.name}</td>
                      <td>
                        {round(num(n.amount), 2)} {n.unit_name.toLowerCase()}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {food.ingredients.length > 0 && (
            <div>
              <h3>Ingredients (USDA recipe amounts)</h3>
              <ul>
                {food.ingredients.map((i) => (
                  <li key={i.position}>
                    {i.description} ({round(num(i.gram_weight))} g)
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}
