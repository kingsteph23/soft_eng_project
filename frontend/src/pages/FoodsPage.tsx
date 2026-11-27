/** Food database browsing, UC8 Save Custom Preset. Placeholder: replace with the real page. */
import { foodsApi } from '../api/endpoints';
import { PagePlaceholder } from '../components/PagePlaceholder';

// Defined once, outside the component, so the placeholder does not re-run it on every render.
const probeFoods = () => foodsApi.search('');

export function FoodsPage() {
  return (
    <PagePlaceholder
      title="Foods & Recipes"
      useCases={[
        'Food Database: browse USDA foods, with portions and ingredients',
        'Recipe Database: browse shared recipes and your own',
        'UC8 Save Custom Preset (custom ingredients and recipes)',
      ]}
      probe={probeFoods}
    />
  );
}
