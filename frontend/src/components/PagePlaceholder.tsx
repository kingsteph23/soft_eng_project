import { useEffect, useState } from 'react';

import { ApiError } from '../api/client';

interface Props {
  title: string;
  useCases: string[];
  /** One call to this page's main backend endpoint, to show whether it is built yet. */
  probe?: () => Promise<unknown>;
}

/**
 * Stand-in for a page whose use cases are not built yet. Replace it with the real page.
 * It calls the page's main endpoint and shows the backend status, so you can see the
 * frontend-backend wiring works before any feature exists.
 */
export function PagePlaceholder({ title, useCases, probe }: Props) {
  const [status, setStatus] = useState<string>(probe ? 'Checking backend…' : '');

  useEffect(() => {
    if (!probe) return;
    probe()
      .then(() => setStatus('Backend endpoint is implemented.'))
      .catch((error: unknown) =>
        setStatus(
          error instanceof ApiError && error.notImplemented
            ? `Backend endpoint not built yet (501): ${error.message}`
            : `Backend error: ${error instanceof Error ? error.message : String(error)}`,
        ),
      );
  }, [probe]);

  return (
    <section>
      <h1>{title}</h1>
      <p className="muted">This page is a placeholder. Use cases it will cover:</p>
      <ul>
        {useCases.map((useCase) => (
          <li key={useCase}>{useCase}</li>
        ))}
      </ul>
      {status && <p className="status">{status}</p>}
    </section>
  );
}
