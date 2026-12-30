/** The outline of an answer while it is on its way. */
export default function Waiting({ text, wide }: { text: string; wide?: boolean }) {
  return (
    <div className={`best waiting ${wide ? "wide" : "tall"}`}>
      <div className="image"><span className="block" /></div>
      <div className="title"><p role="status">{text}</p></div>
      <div className="match" aria-hidden="true">
        <span className="line" />
        <span className="line" />
        <span className="line short" />
      </div>
    </div>
  );
}
