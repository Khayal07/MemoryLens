import { useLayoutEffect, useRef, type ReactNode } from "react";

interface Option<T extends string> {
  value: T;
  face: ReactNode;
  /** For screen readers, if the face is an icon or an abbreviation. */
  name?: string;
}

interface Props<T extends string> {
  group: string;
  label: string;
  options: Option<T>[];
  value: T;
  onChange: (value: T) => void;
}

/** One choice out of a few, always visible. Radio buttons underneath, so arrow keys work. */
export default function Choice<T extends string>({ group, label, options, value, onChange }: Props<T>) {
  const bar = useRef<HTMLDivElement>(null);

  // On a phone the categories are wider than the screen.
  useLayoutEffect(() => {
    const item = bar.current!.querySelector(":checked")!.parentElement!;
    const { left, width } = item.getBoundingClientRect();
    const frame = bar.current!.getBoundingClientRect();
    bar.current!.scrollLeft += left + width / 2 - (frame.left + frame.width / 2);
  }, [value]);

  return (
    <div className={`bar ${group}`} role="radiogroup" aria-label={label} ref={bar}>
      {options.map((option) => (
        <label key={option.value} className="item">
          <input
            type="radio"
            name={group}
            value={option.value}
            aria-label={option.name}
            checked={option.value === value}
            onChange={() => onChange(option.value)}
          />
          <span className="face">{option.face}</span>
        </label>
      ))}
    </div>
  );
}
