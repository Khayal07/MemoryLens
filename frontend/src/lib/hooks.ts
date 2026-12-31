import { useEffect, useRef, useState } from "react";

/** The page title: "History - Misremember", or just the name. */
export function useTitle(page?: string): void {
  useEffect(() => {
    document.title = page ? `${page} - Misremember` : "Misremember";
  }, [page]);
}

/** Moves the focus to a heading, for people who can't see that something new appeared. */
export function useAnnounced(announce?: boolean) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (announce) heading.current?.focus({ preventScroll: true });
  }, [announce]);
  return heading;
}

/** Turns true when a wait has become long. */
export function useSlow(ms: number): boolean {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), ms);
    return () => clearTimeout(timer);
  }, [ms]);
  return slow;
}

/** `mutate`, but a second click before the first is answered does nothing. `isPending` is
 *  too late for that: it changes with the next drawing of the page. */
export function useOnce<T>(mutate: (value: T, options: { onSettled: () => void }) => void) {
  const running = useRef(false);
  return (value: T) => {
    if (running.current) return;
    running.current = true;
    mutate(value, { onSettled: () => (running.current = false) });
  };
}

const KEYBOARD_MIN_HEIGHT = 140;
const isTextField = (element: Element | null) =>
  !!element?.matches("textarea, input:not([type=radio], [type=checkbox], [readonly])");

/** Marks the document while the on-screen keyboard is open. The tab bar hides then, and
 *  the field being typed in stays visible. */
export function useTyping(): void {
  useEffect(() => {
    const viewport = window.visualViewport;
    const root = document.documentElement;
    let fullHeight = viewport?.height ?? 0;

    const mark = (typing: boolean) => root.classList.toggle("typing", typing);
    const onFocus = (event: FocusEvent) => {
      const touch = matchMedia("(pointer: coarse)").matches;
      if (touch && isTextField(event.target as Element)) mark(true);
    };
    const onBlur = () => mark(false);
    // The back button of Android closes the keyboard but leaves the field focused.
    const onResize = () => {
      if (!viewport || viewport.scale > 1.05) return; // pinch zoom
      fullHeight = Math.max(fullHeight, viewport.height);
      const open = fullHeight - viewport.height > KEYBOARD_MIN_HEIGHT;
      const typing = open && isTextField(document.activeElement);
      mark(typing);
      const form = typing && document.activeElement?.closest("form");
      if (form) {
        const covered = form.getBoundingClientRect().bottom - (viewport.offsetTop + viewport.height);
        if (covered > -8) window.scrollBy(0, covered + 8);
      }
    };
    const onTurn = () => (fullHeight = 0);

    document.addEventListener("focusin", onFocus);
    document.addEventListener("focusout", onBlur);
    viewport?.addEventListener("resize", onResize);
    window.addEventListener("orientationchange", onTurn);
    return () => {
      document.removeEventListener("focusin", onFocus);
      document.removeEventListener("focusout", onBlur);
      viewport?.removeEventListener("resize", onResize);
      window.removeEventListener("orientationchange", onTurn);
    };
  }, []);
}
