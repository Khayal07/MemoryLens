import { useLayoutEffect, useRef, type HTMLAttributes, type ReactNode } from "react";
import { createLens, REFRACTS, type Lens, type LensOptions } from "../lib/lens";

interface Props extends HTMLAttributes<HTMLDivElement> {
  /** What is on the items. Without refraction it is drawn again, larger, under the lens. */
  faces: ReactNode[];
  /** The chosen item, -1 if there is none. */
  chosen: number;
  onLand?: (item: number) => void;
  shape?: Pick<LensOptions, "zoom" | "band">;
}

/** A bar of glass. The chosen one of its items is under a lens that can be dragged. */
export default function Glass({ faces, chosen, onLand, shape, className, children, ...rest }: Props) {
  const track = useRef<HTMLDivElement>(null);
  const lens = useRef<Lens>();
  const latest = useRef({ chosen, onLand, shape });
  useLayoutEffect(() => {
    latest.current = { chosen, onLand, shape };
  });

  useLayoutEffect(() => {
    lens.current = createLens(track.current!, {
      ...latest.current.shape,
      chosen: latest.current.chosen,
      onLand: (item) => latest.current.onLand?.(item),
    });
    return () => lens.current?.destroy();
  }, []);
  useLayoutEffect(() => lens.current?.select(chosen), [chosen]);

  return (
    <div className={`glass ${className}`} ref={track} {...rest}>
      <div className="mat" />
      <div className="lens">
        <div className="skin" />
      </div>
      <div className="view">
        <div className="row">{children}</div>
      </div>
      <div className="top" aria-hidden="true">
        {!REFRACTS && (
          <div className="copy">
            <div className="row">
              {faces.map((face, i) => (
                <span key={i} className="item">
                  <span className="face">{face}</span>
                </span>
              ))}
            </div>
          </div>
        )}
        <div className="skin" />
      </div>
    </div>
  );
}
