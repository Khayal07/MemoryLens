/** Moves the glass lens over a row of equal items. components/Glass.tsx draws the parts,
 *  styles/glass.css has the look. */

export interface Spring {
  x: number;
  v: number;
}

/** One exact step of a damped spring (damping below 1). Two short steps give the same curve
 *  as a long one, so a dropped frame doesn't change the movement. */
export function springStep(s: Spring, to: number, dt: number, speed: number, damping: number): void {
  const off = s.x - to;
  const wave = speed * Math.sqrt(1 - damping * damping);
  const b = (s.v + damping * speed * off) / wave;
  const fade = Math.exp(-damping * speed * dt);
  const cos = Math.cos(wave * dt);
  const sin = Math.sin(wave * dt);
  s.x = to + fade * (off * cos + b * sin);
  s.v = fade * (s.v * cos - (damping * speed * b + wave * off) * sin);
}

const clamp = (n: number, low: number, high: number) => Math.min(high, Math.max(low, n));

/** Past the ends the lens follows the finger less and less. */
export function rubber(x: number, low: number, high: number): number {
  const reach = 46;
  const over = x < low ? x - low : x > high ? x - high : 0;
  return clamp(x, low, high) + Math.sign(over) * reach * (1 - 1 / ((Math.abs(over) * 0.5) / reach + 1));
}

/* ---------- refraction ---------- */

/** Only Chromium bends what is behind an element. Safari and every browser on iOS say they
 *  can but don't, so the vendor decides. The others get a blur and a magnified copy. */
export const REFRACTS =
  typeof navigator !== "undefined" &&
  navigator.vendor === "Google Inc." &&
  CSS.supports("backdrop-filter", "url(#a)");

interface Bend {
  /** Width of the rounded edge, and how far it bends the view, in px. */
  band: number;
  push: number;
  /** Magnification of the flat middle. */
  zoom?: number;
  blur?: number;
  /** Below 1, the long sides bend less, because labels are close to them. */
  sides?: number;
}

const SVG = "http://www.w3.org/2000/svg";

function svg<K extends keyof SVGElementTagNameMap>(name: K, attributes: Record<string, string | number>) {
  const element = document.createElementNS(SVG, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, String(value));
  return element;
}

let filters: SVGSVGElement | undefined;
let filterCount = 0;

/** An SVG filter that shows what is behind a w × h capsule as if through glass. */
function addFilter(w: number, h: number, { band, push, zoom = 1, blur = 0, sides = 1 }: Bend) {
  const radius = h / 2;
  const shift = new Float32Array(w * h * 2);
  let max = 0;
  for (let y = 0, i = 0; y < h; y++) {
    for (let x = 0; x < w; x++, i += 2) {
      const px = x + 0.5 - w / 2;
      const py = y + 0.5 - radius;
      const qx = Math.max(Math.abs(px) - (w / 2 - radius), 0) * Math.sign(px);
      const fromAxis = Math.hypot(qx, py) || 1;
      const side = sides + (1 - sides) * Math.abs(qx / fromAxis);
      const edge = clamp(1 - (radius - fromAxis) / (band * side), 0, 1);
      const bend = push * side * (1 - Math.sqrt(1 - edge * edge));
      const middle = 1 - 1 / zoom;
      shift[i] = -px * middle - (qx / fromAxis) * bend;
      shift[i + 1] = -py * middle - (py / fromAxis) * bend;
      max = Math.max(max, Math.abs(shift[i]), Math.abs(shift[i + 1]));
    }
  }

  // The filter reads the shift from the colors of an image: red is sideways, green is up and down.
  const canvas = document.createElement("canvas");
  canvas.width = w;
  canvas.height = h;
  const context = canvas.getContext("2d")!;
  const image = context.createImageData(w, h);
  for (let i = 0; i < w * h; i++) {
    image.data[i * 4] = Math.round(127.5 + (shift[i * 2] / max) * 127.5);
    image.data[i * 4 + 1] = Math.round(127.5 + (shift[i * 2 + 1] / max) * 127.5);
    image.data[i * 4 + 3] = 255;
  }
  context.putImageData(image, 0, 0);

  const box = { x: 0, y: 0, width: w, height: h };
  const filter = svg("filter", {
    id: `glass-${filterCount++}`,
    ...box,
    filterUnits: "userSpaceOnUse",
    "color-interpolation-filters": "sRGB",
  });
  filter.append(
    svg("feImage", { href: canvas.toDataURL(), ...box, preserveAspectRatio: "none", result: "shift" }),
    svg("feDisplacementMap", {
      in: "SourceGraphic",
      in2: "shift",
      scale: max * 2,
      xChannelSelector: "R",
      yChannelSelector: "G",
    }),
  );
  if (blur) filter.append(svg("feGaussianBlur", { stdDeviation: blur }));
  filters ??= document.body.appendChild(svg("svg", { width: 0, height: 0, class: "filters", "aria-hidden": "true" }));
  filters.append(filter);
  return filter;
}

/* ---------- the lens ---------- */

/** How much the lens grows on each side while it is held, in px. */
const LIFT_X = 10;
const LIFT_Y = 7;

interface Press {
  id: number;
  type: string;
  /** Left edge of the bar on the screen. The other places are measured from it. */
  left: number;
  x: number;
  startX: number;
  startY: number;
  /** Scroll position of the row when the press began. */
  scroll: number;
  /** lens: the lens is held. peek: it is on its way to the pressed item. In a row wider than
   *  the screen a press beside the lens waits, and pans the row if it moves. */
  mode: "lens" | "peek" | "wait" | "pan";
  item: number;
  moved: boolean;
  trail: { x: number; t: number }[];
}

export interface LensOptions {
  /** The chosen item, -1 if there is none. */
  chosen: number;
  /** The lens has arrived. Changes that redraw a lot belong here, or they disturb the movement. */
  onLand: (item: number) => void;
  /** Magnification and width of the bending edge. Smaller where labels nearly fill an item. */
  zoom?: number;
  band?: number;
}

export interface Lens {
  select: (item: number) => void;
  destroy: () => void;
}

/** `track` is the bar of components/Glass.tsx. Letting go of the lens clicks the item below it,
 *  so a finger, a mouse, a keyboard and a screen reader all choose in the same way. */
export function createLens(track: HTMLElement, { chosen, onLand, zoom = 1.15, band = 16 }: LensOptions): Lens {
  const find = <T extends HTMLElement>(selector: string) => track.querySelector<T>(selector)!;
  const mat = find(".mat");
  const lens = find(".lens");
  const lensSkin = find(".lens > .skin");
  const top = find(".top");
  const topSkin = find(".top > .skin");
  const view = find(".view");
  const row = find(".view > .row");
  const copy = track.querySelector<HTMLElement>(".copy"); // only without refraction
  const copyRow = track.querySelector<HTMLElement>(".copy > .row");
  const items = [...row.children] as HTMLElement[];
  const controls = items.map((item) => item.querySelector<HTMLElement>("input") ?? item);
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const gone = new AbortController();
  track.classList.toggle("refracts", REFRACTS);

  let index = chosen;
  let landed = index;
  let hidden = index < 0;
  let marked = -1;
  let size: { W: number; H: number; row: number; w: number; h: number; w2: number; h2: number } | null = null;
  let centres: number[] = [];
  let scrollMax = 0;
  let maps: SVGFilterElement[] = [];

  const pos = { x: 0, v: 0 }; // centre of the lens inside the row
  const scroll = { x: 0, v: 0, to: 0 }; // how far the row is scrolled
  const lift = { x: 0, v: 0 }; // 1 while the lens is held or in flight
  const jelly = { x: 0, v: 0 }; // stretch from speed
  const hold = { x: 0, v: 0, to: 0 }; // lens minus finger
  let press: Press | null = null;
  let running = false;
  let request = 0;
  let last = 0;
  let shownBefore = -1;

  /* --- sizes: read here, never while something moves --- */

  function measure() {
    const W = track.offsetWidth;
    const H = track.offsetHeight;
    if (!W) {
      // Not shown at this screen size. It may have been hidden while the lens was held.
      size = press = null;
      running = false;
      cancelAnimationFrame(request);
      return;
    }
    const from = row.getBoundingClientRect().left;
    const boxes = items.map((item) => item.getBoundingClientRect());
    const padding = Math.round(boxes[0].left - from);
    const w = Math.round(boxes[0].width);
    const h = H - padding * 2;
    size = { W, H, row: row.offsetWidth, w, h, w2: w + LIFT_X * 2, h2: h + LIFT_Y * 2 };
    centres = boxes.map((box) => box.left - from + box.width / 2);
    scrollMax = Math.max(0, size.row - W);
    track.classList.toggle("scrolls", scrollMax > 0);
    Object.assign(lens.style, { width: `${w}px`, height: `${h}px` });
    Object.assign(top.style, { width: `${size.w2}px`, height: `${size.h2}px` });
    if (copyRow) Object.assign(copyRow.style, { width: `${size.row}px`, height: `${H}px` });
    if (REFRACTS) {
      const old = maps;
      maps = [
        addFilter(W, H, { band: 15, push: 18 }),
        addFilter(w, h, { band: 10, push: 9 }),
        addFilter(size.w2, size.h2, { band, push: band * 0.9, zoom, blur: 0.3, sides: 0.6 }),
      ];
      [mat, lensSkin, topSkin].forEach((e, i) => e.style.setProperty("--map", `url(#${maps[i].id})`));
      old.forEach((filter) => filter.remove());
    }
    if (!press) {
      pos.x = centres[Math.max(index, 0)];
      pos.v = 0;
      scroll.x = scroll.to = reveal(Math.max(index, 0));
      rest();
    }
    if (!track.classList.contains("ready")) {
      track.classList.add("ready");
      lift.x = 0.08; // too little to see, but the shaders are built now and not in the first drag
      start();
    }
  }

  /** Scroll position that shows an item and a part of its neighbour. */
  function reveal(item: number) {
    const { w, W } = size!;
    const right = clamp(centres[item] + w * 0.95 - W, 0, scrollMax);
    const left = clamp(centres[item] - w * 0.95, 0, scrollMax);
    return clamp(scroll.to, right, left);
  }

  const nearest = (x: number) =>
    centres.reduce((best, c, i) => (Math.abs(c - x) < Math.abs(centres[best] - x) ? i : best), 0);

  /* --- drawing: transforms and opacity, and without refraction the clip of the label row --- */

  function draw() {
    const { W, H, w, h, w2, h2 } = size!;
    const up = clamp(lift.x, 0, 1.15);
    const stretch = calm.matches ? 0 : clamp(jelly.x, -0.35, 1.1);
    const nowW = (w + LIFT_X * 2 * up) * (1 + 0.15 * stretch);
    const nowH = (h + LIFT_Y * 2 * up) * (1 - 0.08 * stretch);
    const x = pos.x - scroll.x;
    const shown = clamp(up * 3, 0, 1);
    row.style.transform = scroll.x ? `translate3d(${-scroll.x}px,0,0)` : "";
    lens.style.transform = `translate3d(${x - w / 2}px,${(H - h) / 2}px,0) scale(${nowW / w},${nowH / h})`;
    top.style.transform = `translate3d(${x - w2 / 2}px,${(H - h2) / 2}px,0) scale(${nowW / w2},${nowH / h2})`;
    if (shown !== shownBefore) {
      shownBefore = shown;
      topSkin.style.opacity = String(shown);
      if (copy) copy.style.opacity = String(shown);
      else lensSkin.style.opacity = String(1 - shown);
    }
    if (scrollMax) {
      track.style.setProperty("--fade-l", scroll.x > 2 ? "transparent" : "#000");
      track.style.setProperty("--fade-r", scroll.x < scrollMax - 2 ? "transparent" : "#000");
    }
    if (!copyRow) return mark(nearest(pos.x));
    // The labels under the lens are a magnified copy, and the lens cuts the real ones out.
    const magnified = 1 + (zoom - 1) * up;
    const sx = (magnified * w2) / nowW;
    const sy = (magnified * h2) / nowH;
    copyRow.style.transform = `translate3d(${w2 / 2 - pos.x * sx}px,${h2 / 2 - (H / 2) * sy}px,0) scale(${sx},${sy})`;
    const r = Math.min(nowW, nowH) / 2;
    const [left, right] = [x - nowW / 2 + r, x + nowW / 2 - r];
    const [above, below] = [(H - nowH) / 2, (H + nowH) / 2];
    const arc = `A${r} ${r} 0 0 1`;
    const bar = `M-9-9H${W + 9}V${H + 9}H-9Z`;
    const hole = `M${left} ${above}H${right}${arc} ${right} ${below}H${left}${arc} ${left} ${above}Z`;
    view.style.clipPath = `path(evenodd,"${bar}${hole}")`;
  }

  function mark(item: number) {
    if (item === marked) return;
    marked = item;
    items.forEach((element, i) => element.classList.toggle("on", i === item));
  }

  function hide(hide: boolean) {
    hidden = hide;
    track.classList.toggle("empty", hide);
  }

  /** The lens appears on an item, because it was nowhere before. */
  function appear(item: number) {
    pos.x = centres[item];
    pos.v = 0;
    hide(false);
  }

  /* --- the loop runs only while something moves --- */

  function start() {
    if (running || !size) return;
    running = true;
    last = performance.now();
    track.classList.add("moving");
    if (copy) mark(-1);
    request = requestAnimationFrame(frame);
  }

  function rest() {
    running = false;
    cancelAnimationFrame(request);
    lift.x = lift.v = jelly.x = jelly.v = 0;
    draw();
    view.style.clipPath = "";
    track.classList.remove("moving");
    hide(index < 0);
    mark(index);
    land();
  }

  function land() {
    if (landed === index || press) return;
    landed = index;
    if (index >= 0) onLand(index);
  }

  function frame(now: number) {
    const dt = clamp((now - last) / 1000, 0, 0.05);
    last = now;
    const still = calm.matches;
    let moving: boolean;
    let speed: number;
    let high = 1;

    if (press?.mode === "lens") {
      speed = fingerSpeed(press, now);
      moving = followFinger(press, speed, dt) || Math.abs(hold.x - hold.to) > 0.1 || speed !== 0;
    } else {
      const to = centres[press?.mode === "peek" ? press.item : Math.max(index, 0)];
      const panning = press?.mode === "pan";
      if (panning) {
        scroll.x = rubber(press!.scroll - (press!.x - press!.startX), 0, scrollMax);
        scroll.v = 0;
      } else if (still) scroll.x = scroll.to;
      else springStep(scroll, scroll.to, dt, 15, 0.95);
      if (still) {
        pos.x = to;
        pos.v = 0;
      } else springStep(pos, to, dt, 17, 0.74);
      speed = pos.v;
      const off = Math.abs(pos.x - to);
      moving = panning || off > 0.15 || Math.abs(pos.v) > 5 || Math.abs(scroll.x - scroll.to) > 0.15;
      if (off < 4) land();
      if (press?.mode !== "peek") high = clamp(off / (size!.w * 0.55), 0, 1);
    }
    if (still) high = 0;
    springStep(lift, high, dt, high ? 30 : 20, 0.72);
    springStep(jelly, still ? 0 : clamp(Math.abs(speed) / 1500, 0, 1), dt, 24, 0.5);
    const settled =
      Math.max(Math.abs(lift.x - high), Math.abs(jelly.x)) < 0.004 &&
      Math.max(Math.abs(lift.v), Math.abs(jelly.v)) < 0.05;

    if (moving || !settled) {
      draw();
      request = requestAnimationFrame(frame);
    } else if (press) {
      draw();
      running = false; // held still: the next move starts it again
    } else {
      pos.x = centres[Math.max(index, 0)];
      pos.v = 0;
      scroll.x = scroll.to;
      rest();
    }
  }

  /** The lens stays under the finger. True while the row moves on, because it is held at an end. */
  function followFinger(press: Press, speed: number, dt: number): boolean {
    const { W } = size!;
    let scrolling = false;
    if (calm.matches) {
      hold.x = hold.to;
      hold.v = 0;
    } else springStep(hold, hold.to, dt, 40, 0.9);
    if (scrollMax && press.moved) {
      const zone = 46;
      const push = press.x < zone ? press.x / zone - 1 : press.x > W - zone ? 1 - (W - press.x) / zone : 0;
      scroll.x = scroll.to = clamp(scroll.x + clamp(push, -1, 1) * 620 * dt, 0, scrollMax);
      scroll.v = 0;
      scrolling = push !== 0 && scroll.x > 0 && scroll.x < scrollMax;
    }
    const low = Math.max(centres[0] - scroll.x, centres[0]);
    const high = Math.min(centres[centres.length - 1] - scroll.x, W - centres[0]);
    pos.x = rubber(press.x + hold.x, low, high) + scroll.x;
    pos.v = speed + hold.v;
    return scrolling;
  }

  /* --- finger and mouse --- */

  const itemAt = (x: number) => nearest(clamp(x + scroll.x, centres[0], centres[centres.length - 1]));

  /** In px per second, over the last 90 ms. */
  function fingerSpeed({ trail }: Press, now: number) {
    while (trail.length > 2 && now - trail[0].t > 90) trail.shift();
    const first = trail[0];
    const latest = trail[trail.length - 1];
    if (now - latest.t > 60 || latest.t - first.t < 4) return 0;
    return ((latest.x - first.x) / (latest.t - first.t)) * 1000;
  }

  function grab(press: Press, to: number) {
    press.mode = "lens";
    hold.x = pos.x - scroll.x - press.x;
    hold.v = pos.v;
    hold.to = to;
  }

  function onDown(e: PointerEvent) {
    swallow = false;
    const modified = e.ctrlKey || e.metaKey || e.shiftKey || e.altKey;
    if (press || !size || !e.isPrimary || e.button || modified) return;
    const left = track.getBoundingClientRect().left;
    const x = e.clientX - left;
    const item = itemAt(x);
    if (hidden) appear(item);
    press = {
      id: e.pointerId,
      type: e.pointerType,
      left,
      x,
      startX: x,
      startY: e.clientY,
      scroll: scroll.x,
      mode: scrollMax ? "wait" : "peek",
      item,
      moved: false,
      trail: [{ x, t: e.timeStamp }],
    };
    const lensX = pos.x - scroll.x;
    if (Math.abs(x - lensX) <= size.w / 2 + 2) grab(press, lensX - x);
    start();
  }

  function onMove(e: PointerEvent) {
    if (!press || e.pointerId !== press.id) return;
    if (!e.buttons) return onUp(e); // the button was released outside the window
    press.x = e.clientX - press.left;
    press.trail.push({ x: press.x, t: e.timeStamp });
    if (!press.moved && Math.hypot(press.x - press.startX, e.clientY - press.startY) > 5) {
      press.moved = true;
      track.setPointerCapture(press.id); // not earlier, or the browser would send clicks to the bar
      if (press.mode === "peek") {
        const v = pos.v;
        grab(press, 0);
        hold.v = v - fingerSpeed(press, e.timeStamp);
      } else if (press.mode === "wait") {
        press.mode = "pan";
        press.startX = press.x;
      }
    }
    start();
  }

  function onUp(e: PointerEvent) {
    if (!press || e.pointerId !== press.id) return;
    const { mode, moved, type, x } = press;
    const cancelled = e.type === "pointercancel";
    const speed = cancelled || !moved ? 0 : fingerSpeed(press, e.timeStamp);
    press = null;
    swallow = !cancelled;
    setTimeout(() => (swallow = false), 400);
    start();
    if (mode === "pan") {
      scroll.v = -speed;
      scroll.to = clamp(scroll.x - speed * 0.22, 0, scrollMax);
      return;
    }
    if (cancelled && index < 0) return rest();
    let target = cancelled ? index : itemAt(x);
    if (moved && !cancelled) {
      pos.v = clamp(speed, -4000, 4000);
      target = nearest(pos.x + pos.v * 0.11); // a flick carries on
    }
    if (target === index) scroll.to = reveal(index);
    // A tap counts on the current item too: its link may lead back to the start of the page.
    if (cancelled || (moved && target === index)) return;
    controls[target].click();
    if (type === "mouse") controls[target].focus({ preventScroll: true });
  }

  /** The browser's own click, after a press that was already handled. Clicks from the
   *  keyboard have no detail. */
  let swallow = false;
  function onClick(e: MouseEvent) {
    if (!swallow || !e.isTrusted || !e.detail) return;
    e.preventDefault();
    e.stopPropagation();
  }

  const { signal } = gone;
  track.addEventListener("pointerdown", onDown, { signal });
  addEventListener("pointermove", onMove, { signal });
  addEventListener("pointerup", onUp, { signal });
  addEventListener("pointercancel", onUp, { signal });
  track.addEventListener("click", onClick, { signal, capture: true });
  track.addEventListener("dragstart", (e) => e.preventDefault(), { signal });
  // Dragging the lens must not scroll the page or go back.
  track.addEventListener("touchstart", (e) => e.cancelable && e.preventDefault(), { signal, passive: false });
  // Older browsers scroll the row themselves when an item gets the focus.
  view.addEventListener("scroll", () => (view.scrollLeft = 0), { signal });
  const observer = new ResizeObserver(() => {
    const same = size
      ? track.offsetWidth === size.W && track.offsetHeight === size.H && row.offsetWidth === size.row
      : !track.offsetWidth;
    if (!same) measure();
  });
  observer.observe(track);
  observer.observe(row);
  hide(hidden);
  mark(index);
  measure();

  return {
    select(item) {
      if (item === index) return;
      index = item;
      if (!size) return land();
      if (item < 0) return press ? undefined : rest();
      if (hidden) appear(item);
      scroll.to = reveal(item);
      start();
    },
    destroy() {
      gone.abort();
      observer.disconnect();
      cancelAnimationFrame(request);
      maps.forEach((filter) => filter.remove());
    },
  };
}
