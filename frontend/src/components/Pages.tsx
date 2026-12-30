import { useLayoutEffect, useState, type ReactNode } from "react";
import { Link, useLocation } from "react-router-dom";
import Glass from "./Glass";

interface Page {
  path: string;
  face: ReactNode;
  /** Other pages that belong to this one. */
  covers?: (pathname: string) => boolean;
}

interface Props {
  name: string;
  label: string;
  pages: Page[];
  shape?: { zoom: number; band: number };
}

/** Links to the main pages. The lens leaves at the click, also if the page has yet to load. */
export default function Pages({ name, label, pages, shape }: Props) {
  const { pathname, key } = useLocation();
  const current = pages.findIndex(({ path, covers }) => path === pathname || covers?.(pathname));
  const [chosen, setChosen] = useState(current);
  useLayoutEffect(() => setChosen(current), [current, key]);
  // Going back before a page has loaded changes neither of the two.
  useLayoutEffect(() => {
    const goBack = () => setChosen(current);
    addEventListener("popstate", goBack);
    return () => removeEventListener("popstate", goBack);
  }, [current]);

  return (
    <Glass
      className={name}
      role="navigation"
      aria-label={label}
      faces={pages.map(({ face }) => face)}
      chosen={chosen}
      shape={shape}
    >
      {pages.map(({ path, face }, i) => (
        <Link
          key={path}
          className="item"
          to={path}
          aria-current={i === current ? "page" : undefined}
          onClick={(e) => {
            const newTab = e.ctrlKey || e.metaKey || e.shiftKey || e.altKey;
            if (!newTab) setChosen(i);
          }}
        >
          <span className="face">{face}</span>
        </Link>
      ))}
    </Glass>
  );
}
