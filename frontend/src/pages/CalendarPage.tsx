/** UC11 View Progress Calendar. Placeholder: replace with the real page. */
import { progressApi } from '../api/endpoints';
import { PagePlaceholder } from '../components/PagePlaceholder';

export function CalendarPage() {
  return (
    <PagePlaceholder
      title="Progress Calendar"
      useCases={['UC11 View Progress Calendar']}
      probe={progressApi.calendar}
    />
  );
}
