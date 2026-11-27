/**
 * Placeholder pages, one per screen in the state diagram. When you build a use case, move its
 * page into its own file (e.g. pages/MealPlanPage.tsx) and replace the placeholder.
 */
import { foodsApi, mealPlansApi, progressApi, surveyApi } from '../api/endpoints';
import { PagePlaceholder } from '../components/PagePlaceholder';

const probeFoods = () => foodsApi.search('');

export function SurveyPage() {
  return (
    <PagePlaceholder
      title="Dietary Survey"
      useCases={['UC4 Take Dietary Survey', 'UC3 Select Planning Mode']}
      probe={surveyApi.current}
    />
  );
}

export function MealPlanPage() {
  return (
    <PagePlaceholder
      title="Meal Plan"
      useCases={['UC6 View Meal Plan', 'UC7 Edit Meal Plan', 'UC9 Log Eaten Food']}
      probe={mealPlansApi.week}
    />
  );
}

export function FoodsPage() {
  return (
    <PagePlaceholder
      title="Foods & Recipes"
      useCases={['Food database (USDA FoodData Central)', 'UC8 Save Custom Preset']}
      probe={probeFoods}
    />
  );
}

export function GoalsPage() {
  return (
    <PagePlaceholder
      title="Goals & Progress"
      useCases={[
        'UC10 View Goals and Progress',
        'UC12 Update Goals',
        'UC14 Record Body Weight',
        'UC13 Recalculate Progress (automatic)',
      ]}
      probe={progressApi.goalsPage}
    />
  );
}

export function CalendarPage() {
  return (
    <PagePlaceholder
      title="Progress Calendar"
      useCases={['UC11 View Progress Calendar']}
      probe={progressApi.calendar}
    />
  );
}
