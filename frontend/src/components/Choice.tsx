import { useLayoutEffect, useState, type ReactNode } from "react";
import { flushSync } from "react-dom";
import Glass from "./Glass";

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
  /** At once. */
  onChange?: (value: T) => void;
  /** When the lens has arrived. */
  onLand?: (value: T) => void;
}

/** One choice out of a few, always visible. Radio buttons underneath, so arrow keys work. */
export default function Choice<T extends string>({ group, label, options, value, onChange, onLand }: Props<T>) {
  const current = options.findIndex((option) => option.value === value);
  const [chosen, setChosen] = useState(current);
  useLayoutEffect(() => setChosen(current), [current]);

  return (
    <Glass
      className={group}
      role="radiogroup"
      aria-label={label}
      faces={options.map((option) => option.face)}
      chosen={chosen}
      // At once, or a click in the same moment would be overwritten by the older choice.
      onLand={(i) => flushSync(() => onLand?.(options[i].value))}
    >
      {options.map((option, i) => (
        <label key={option.value} className="item">
          <input
            type="radio"
            name={group}
            value={option.value}
            aria-label={option.name}
            checked={i === chosen}
            onChange={() => {
              setChosen(i);
              onChange?.(option.value);
            }}
          />
          <span className="face">{option.face}</span>
        </label>
      ))}
    </Glass>
  );
}
