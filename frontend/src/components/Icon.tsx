/** `shape` is filled while the icon is chosen in a bar, `cut` is then drawn on top of it. */
const ICONS = {
  search: { line: "M10.8 4.5a6.3 6.3 0 1 0 0 12.6 6.3 6.3 0 0 0 0-12.6ZM15.6 15.6 20 20" },
  history: { shape: "M12 3.8a8.2 8.2 0 1 0 0 16.4 8.2 8.2 0 0 0 0-16.4Z", cut: "M12 7.6V12l2.9 1.9" },
  collections: {
    shape:
      "M6.6 8.4h10.8A2.6 2.6 0 0 1 20 11v6.4a2.6 2.6 0 0 1-2.6 2.6H6.6A2.6 2.6 0 0 1 4 17.4V11a2.6 2.6 0 0 1 2.6-2.6Z",
    line: "M6.6 5.4h10.8",
  },
  more: { line: "M4.5 7.5h15M4.5 12h15M4.5 16.5h15" },
  dark: { shape: "M19.4 14.2A7.8 7.8 0 0 1 9.8 4.6a7.8 7.8 0 1 0 9.6 9.6Z" },
  light: {
    shape: "M12 8.1a3.9 3.9 0 1 0 0 7.8 3.9 3.9 0 0 0 0-7.8Z",
    line: "M12 3.4v1.8M12 18.8v1.8M3.4 12h1.8M18.8 12h1.8M5.9 5.9l1.3 1.3M16.8 16.8l1.3 1.3M18.1 5.9l-1.3 1.3M7.2 16.8l-1.3 1.3",
  },
  mic: {
    line: "M12 3.5a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0v-5a3 3 0 0 0-3-3ZM5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v2.5",
  },
  down: { line: "m7 10 5 5 5-5" },
} satisfies Record<string, { shape?: string; line?: string; cut?: string }>;

export default function Icon({ name }: { name: keyof typeof ICONS }) {
  return (
    <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
      {Object.entries(ICONS[name]).map(([part, d]) => (
        <path key={part} className={part} d={d} />
      ))}
    </svg>
  );
}
