import { useState, useCallback } from 'react';
import { useInterval } from './useInterval';

export function useCountdown(initialSeconds, { onComplete, onTick } = {}) {
  const [secondsLeft, setSecondsLeft] = useState(initialSeconds);
  const [isRunning, setIsRunning] = useState(false);

  useInterval(
    () => {
      setSecondsLeft((prev) => {
        if (prev <= 1) {
          setIsRunning(false);
          if (onComplete) onComplete();
          return 0;
        }
        const next = prev - 1;
        if (onTick) onTick(next);
        return next;
      });
    },
    isRunning ? 1000 : null
  );

  const start = useCallback(() => {
    setSecondsLeft((prev) => (prev === 0 ? initialSeconds : prev));
    setIsRunning(true);
  }, [initialSeconds]);

  const pause = useCallback(() => setIsRunning(false), []);
  const resume = useCallback(() => {
    setSecondsLeft((prev) => {
      if (prev > 0) setIsRunning(true);
      return prev;
    });
  }, []);
  const reset = useCallback(
    (nextSeconds = initialSeconds) => {
      setIsRunning(false);
      setSecondsLeft(nextSeconds);
    },
    [initialSeconds]
  );

  return { secondsLeft, setSecondsLeft, isRunning, start, pause, resume, reset };
}
