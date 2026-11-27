/** UC6 View Meal Plan, UC7 Edit Meal Plan, UC9 Log Eaten Food. Placeholder: replace with the real page. */
import { mealPlansApi } from '../api/endpoints';
import { PagePlaceholder } from '../components/PagePlaceholder';

export function MealPlanPage() {
  return (
    <PagePlaceholder
      title="Meal Plan"
      useCases={['UC6 View Meal Plan', 'UC7 Edit Meal Plan', 'UC9 Log Eaten Food']}
      probe={mealPlansApi.week}
    />
  );
}
