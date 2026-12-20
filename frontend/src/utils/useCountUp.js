import { useEffect, useState } from 'react';

export function useCountUp(target, duration = 720, triggerKey = 0) {
  const numericTarget = Number(target);
  const valid = Number.isFinite(numericTarget);
  const [display, setDisplay] = useState(valid ? numericTarget : 0);

  useEffect(() => {
    if (!valid) {
      setDisplay(0);
      return;
    }
    let rafId = null;
    const start = performance.now();
    const from = 0;

    const tick = (now) => {
      const elapsed = now - start;
      const t = Math.min(1, elapsed / duration);
      // out-expo ease
      const eased = t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
      setDisplay(from + (numericTarget - from) * eased);
      if (t < 1) {
        rafId = requestAnimationFrame(tick);
      }
    };
    rafId = requestAnimationFrame(tick);
    return () => {
      if (rafId) cancelAnimationFrame(rafId);
    };
  }, [numericTarget, valid, duration, triggerKey]);

  return display;
}
