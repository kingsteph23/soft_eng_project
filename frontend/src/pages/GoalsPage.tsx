/** UC10, UC12, UC14 (UC13 runs automatically). Placeholder: replace with the real page. */
import { progressApi } from '../api/endpoints';
import { PagePlaceholder } from '../components/PagePlaceholder';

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
