import { useIsFocused } from 'expo-router';
import { useState } from 'react';

import { ErrorModal } from './ErrorModal';
import type { AppError } from './errors';

/** Modal da falha que impede a tela inteira. Só a tela à mostra o abre. */
export function ScreenFailure({
  failure,
  onRetry,
}: {
  failure: AppError | null;
  onRetry: () => void;
}) {
  const focused = useIsFocused();
  const [wasFocused, setWasFocused] = useState(focused);
  // Falha já fechada, ou que aconteceu com a tela coberta: fica só o aviso do local.
  const [dismissed, setDismissed] = useState<AppError | null>(null);
  if (focused !== wasFocused) {
    setWasFocused(focused);
    if (focused) setDismissed(failure);
  }
  if (!focused || !wasFocused || !failure || failure === dismissed) return null;
  return <ErrorModal error={failure} onRetry={onRetry} onClose={() => setDismissed(failure)} />;
}
