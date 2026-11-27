/** UC4 Take Dietary Survey, UC3 Select Planning Mode. Placeholder: replace with the real page. */
import { surveyApi } from '../api/endpoints';
import { PagePlaceholder } from '../components/PagePlaceholder';

export function SurveyPage() {
  return (
    <PagePlaceholder
      title="Dietary Survey"
      useCases={['UC4 Take Dietary Survey', 'UC3 Select Planning Mode']}
      probe={surveyApi.current}
    />
  );
}
