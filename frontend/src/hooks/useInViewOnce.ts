import { useEffect, useState, type RefObject } from 'react';

/**
 * Reports whether `ref` has entered the viewport at least once.
 * Defaults to true when IntersectionObserver is unavailable (SSR, legacy browsers,
 * or test environments) so content and visualizations always reach their final state.
 */
export function useInViewOnce(
  ref: RefObject<Element | null>,
  rootMargin = '0px 0px -24px 0px',
): boolean {
  const [inView, setInView] = useState<boolean>(
    () => typeof window === 'undefined' || typeof IntersectionObserver === 'undefined',
  );

  useEffect(() => {
    if (inView) return;
    const el = ref.current;
    if (!el || typeof IntersectionObserver === 'undefined') {
      setInView(true);
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) {
          setInView(true);
          observer.disconnect();
        }
      },
      { rootMargin, threshold: 0.05 },
    );

    observer.observe(el);
    return () => observer.disconnect();
  }, [inView, ref, rootMargin]);

  return inView;
}
