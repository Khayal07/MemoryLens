import { useState } from "react";
import { webUrl } from "../lib/links";

/** A small cover. Where there is none, the title takes its place. */
export default function Poster({ url, title }: { url: string | null; title: string }) {
  const [broken, setBroken] = useState(false);
  const src = webUrl(url)?.href;
  if (!src || broken) return <span className="poster blank">{title}</span>;
  return <img className="poster" src={src} alt="" loading="lazy" onError={() => setBroken(true)} />;
}
