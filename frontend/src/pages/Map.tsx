import { useQuery } from "@tanstack/react-query";
import {
  forceCollide,
  forceLink,
  forceManyBody,
  forceSimulation,
  forceX,
  forceY,
  type SimulationLinkDatum,
  type SimulationNodeDatum,
} from "d3-force";
import { useLayoutEffect, useMemo, useRef } from "react";
import { ErrorNotice, Notice } from "../components/Notice";
import Poster from "../components/Poster";
import { useI18n } from "../i18n/LanguageContext";
import { api } from "../lib/api";
import { useTitle } from "../lib/hooks";
import { webUrl } from "../lib/links";
import type { MapNode, MapResponse } from "../lib/types";

/** Room for a cover with its title below. */
const NODE = { width: 96, height: 150 };
const MARGIN = 24;

export default function Map() {
  const { t } = useI18n();
  const map = useQuery({ queryKey: ["map"], queryFn: api.map });
  useTitle(t("nav.map"));
  return (
    <>
      <h1>{t("nav.map")}</h1>
      <p className="soft">{t("map.hint")}</p>
      {map.isPending && <p className="soft">{t("loading")}</p>}
      {map.isError && <ErrorNotice error={map.error} retry={() => void map.refetch()} />}
      {map.data?.nodes.length === 0 && (
        <Notice title={t("map.empty")}>
          <p>{t("map.emptyHint")}</p>
        </Notice>
      )}
      {!!map.data?.nodes.length && <Drawing map={map.data} />}
    </>
  );
}

/** Larger than the screen if it has to be, and scrolled like any other content. */
function Drawing({ map }: { map: MapResponse }) {
  const { t } = useI18n();
  const box = useRef<HTMLDivElement>(null);
  const { nodes, links, width, height } = useMemo(() => arrange(map), [map]);

  useLayoutEffect(() => {
    const element = box.current!;
    element.scrollTo(
      (element.scrollWidth - element.clientWidth) / 2,
      (element.scrollHeight - element.clientHeight) / 2,
    );
  }, [width, height]);

  return (
    <div className="map" ref={box} tabIndex={0} role="region" aria-label={t("nav.map")}>
      <div style={{ width, height }}>
        <svg width={width} height={height} aria-hidden="true">
          {links.map((link, i) => (
            <line key={i} {...link} strokeWidth={1 + link.opacity * 2} />
          ))}
        </svg>
        <ul>
          {nodes.map(({ node, left, top }) => (
            <li key={node.id} style={{ left, top, width: NODE.width }}>
              <Cover node={node} />
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function Cover({ node }: { node: MapNode }) {
  const source = webUrl(node.source_url);
  const face = (
    <>
      <Poster url={node.image_url} title="" />
      <span className="caption">{node.title}</span>
    </>
  );
  return source ? <a href={source.href} target="_blank" rel="noopener">{face}</a> : face;
}

interface Spot extends SimulationNodeDatum {
  id: number;
  node: MapNode;
}

/** Pulls similar titles together and keeps the rest apart. */
function arrange(map: MapResponse) {
  const spots: Spot[] = map.nodes.map((node) => ({ id: node.id, node }));
  const pulls: SimulationLinkDatum<Spot>[] = map.edges.map(({ a, b }) => ({ source: a, target: b }));
  forceSimulation(spots)
    .force("similar", forceLink<Spot, SimulationLinkDatum<Spot>>(pulls).id((spot) => spot.id).distance(130))
    .force("apart", forceManyBody().strength(-220))
    .force("space", forceCollide(88))
    .force("x", forceX().strength(0.05))
    .force("y", forceY().strength(0.09))
    .stop()
    .tick(300);

  const x = spots.map((spot) => spot.x!);
  const y = spots.map((spot) => spot.y!);
  const left = Math.min(...x) - NODE.width / 2 - MARGIN;
  const top = Math.min(...y) - NODE.height / 2 - MARGIN;
  return {
    width: Math.max(...x) + NODE.width / 2 + MARGIN - left,
    height: Math.max(...y) + NODE.height / 2 + MARGIN - top,
    nodes: spots.map((spot) => ({
      node: spot.node,
      left: spot.x! - NODE.width / 2 - left,
      top: spot.y! - NODE.height / 2 - top,
    })),
    links: pulls.map(({ source, target }, i) => ({
      x1: (source as Spot).x! - left,
      y1: (source as Spot).y! - top,
      x2: (target as Spot).x! - left,
      y2: (target as Spot).y! - top,
      opacity: map.edges[i].weight,
    })),
  };
}
