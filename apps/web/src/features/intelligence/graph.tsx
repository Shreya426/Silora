import { useEffect, useMemo, useState, useRef } from "react";
import {
  ZoomIn,
  ZoomOut,
  Maximize,
  Scan,
  Sun,
  Moon,
  Download,
  Tags,
} from "lucide-react";
import {
  labelPositions,
  layout,
  frame,
  exportGraph,
  type Point,
} from "./layout";
import { tint, readable, type Run } from "./types";

export function Graph({
  run,
  fictional = false,
  selected,
  pick,
  route,
  inspect,
}: {
  run: { analysis: Pick<Run["analysis"], "nodes" | "edges"> };
  fictional?: boolean;
  selected: string;
  pick: (s: string) => void;
  route: string[];
  inspect: (ids: string[]) => void;
}) {
  const { nodes, edges } = run.analysis;
  const svg = useRef<SVGSVGElement>(null),
    box = useRef<HTMLDivElement>(null);
  const [viewport, setViewport] = useState({ width: 900, height: 540 });
  useEffect(() => {
    const canvas = svg.current;
    if (!canvas) return;
    const observer = new ResizeObserver(([{ contentRect }]) => {
      if (contentRect.width && contentRect.height)
        setViewport({ width: contentRect.width, height: contentRect.height });
    });
    observer.observe(canvas);
    return () => observer.disconnect();
  }, []);
  const [dark, setDark] = useState(true),
    [labels, setLabels] = useState(true),
    [kind, setKind] = useState(""),
    [relation, setRelation] = useState(""),
    [query, setQuery] = useState(""),
    [hover, setHover] = useState(""),
    [local, setLocal] = useState(false),
    [failure, setFailure] = useState("");
  const [zoom, setZoom] = useState(1),
    [pan, setPan] = useState({ x: 0, y: 0 }),
    [moved, setMoved] = useState<Record<string, Point>>({});
  const gesture = useRef<{
    id: string;
    x: number;
    y: number;
    start: Point;
    drag: boolean;
  } | null>(null);
  useEffect(() => {
    const el = svg.current;
    if (!el) return;
    function wheel(e: WheelEvent) {
      if (e.ctrlKey || e.shiftKey || document.fullscreenElement) {
        e.preventDefault();
        setZoom((z) =>
          Math.min(10, Math.max(0.2, z * Math.exp(-e.deltaY * 0.0015))),
        );
      }
    }
    el.addEventListener("wheel", wheel, { passive: false });
    return () => el.removeEventListener("wheel", wheel);
  }, []);
  const base = useMemo(() => layout(nodes, edges), [nodes, edges]);
  const point = (id: string) => moved[id] || base.get(id)!;
  const focus = hover || selected;
  const nearby = new Set(
    edges
      .filter((e) => [e.source, e.target].includes(focus))
      .flatMap((e) => [e.source, e.target]),
  );
  const neighbours = new Set(
    edges
      .filter((e) => e.source === selected || e.target === selected)
      .flatMap((e) => [e.source, e.target]),
  );
  const visible = nodes.filter(
    (n) =>
      (!kind || n.kind === kind) &&
      (!local || !selected || n.id === selected || neighbours.has(n.id)),
  );
  const ids = new Set(visible.map((n) => n.id));
  const [certainty, setCertainty] = useState("");
  const lines = edges.filter(
    (e) =>
      ids.has(e.source) &&
      ids.has(e.target) &&
      (!relation || e.relation === relation),
  );
  const bounds = useMemo(() => frame(Array.from(base.values())), [base]);
  const w = (bounds.width + (viewport.width < 480 ? 110 : 0)) / zoom,
    h = bounds.height / zoom;
  const fontSize =
    visible.length < 30
      ? Math.max(
          13,
          Math.min(34, 12 * Math.max(w / viewport.width, h / viewport.height)),
        )
      : Math.min(28, Math.max(12, bounds.width / 70 / zoom));
  const priority = new Set([focus, ...route]);
  const textPositions = labelPositions(
    visible.filter(
      (n) =>
        priority.has(n.id) ||
        (labels &&
          (visible.length < 45 ||
            zoom > 1.7 ||
            n.degree > (visible.length > 90 ? 6 : 3) ||
            nearby.has(n.id) ||
            (!!query && n.label.toLowerCase().includes(query.toLowerCase())))),
    ),
    point,
    fontSize,
    priority,
  );
  function fit() {
    setMoved({});
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }
  function scale(k: number) {
    setZoom((z) => Math.min(10, Math.max(0.2, z * k)));
  }
  function choose(id: string) {
    pick(id);
    inspect(nodes.find((n) => n.id === id)?.records || []);
  }
  const tools = [
    ["Zoom in", ZoomIn, () => scale(1.3)],
    ["Zoom out", ZoomOut, () => scale(1 / 1.3)],
    ["Fit graph", Scan, fit],
    ["Toggle labels", Tags, () => setLabels(!labels)],
    [
      dark ? "Light graph" : "Dark graph",
      dark ? Sun : Moon,
      () => setDark(!dark),
    ],
  ] as const;
  return (
    <div ref={box} className={"atlas " + (dark ? "night" : "day")}>
      <div className="atlas-key">
        {fictional && "Fictional case study · "}
        {nodes.length} nodes · {edges.filter((e) => e.confirmed).length}{" "}
        confirmed · Candidate links {edges.filter((e) => !e.confirmed).length} ·{" "}
        {new Set(nodes.map((n) => n.component)).size} components
      </div>
      <div className="atlas-tools">
        <select
          aria-label="Relationship status"
          value={certainty}
          onChange={(e) => setCertainty(e.target.value)}
        >
          <option value="">All links</option>
          <option>Confirmed</option>
          <option>Candidate</option>
        </select>
        <input
          type="search"
          aria-label="Search graph"
          placeholder="Find a node"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <select
          aria-label="Node type"
          value={kind}
          onChange={(e) => setKind(e.target.value)}
        >
          <option value="">All nodes</option>
          {Array.from(new Set(nodes.map((n) => n.kind))).map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <select
          aria-label="Relationship type"
          value={relation}
          onChange={(e) => setRelation(e.target.value)}
        >
          <option value="">All links</option>
          {Array.from(new Set(edges.map((e) => e.relation))).map((k) => (
            <option value={k} key={k}>
              {readable(k)}
            </option>
          ))}
        </select>
        <div>
          {tools.map(([label, Icon, act]) => (
            <button
              type="button"
              title={label}
              aria-label={label}
              key={label}
              onClick={act}
            >
              <Icon size={17} />
            </button>
          ))}
          <button
            aria-label="Full screen"
            title="Full screen"
            onClick={() => {
              void (
                document.fullscreenElement
                  ? document.exitFullscreen()
                  : box.current!.requestFullscreen()
              ).catch(() => setFailure("Full screen unavailable."));
            }}
          >
            <Maximize size={17} />
          </button>
          <button
            aria-label="Save PNG"
            title="Save PNG"
            onClick={() => {
              if (
                window.confirm(
                  "Save a private graph image with the visible evidence labels?",
                )
              )
                void exportGraph(svg.current!, dark, fictional).catch(() =>
                  setFailure("Image export failed."),
                );
            }}
          >
            <Download size={17} />
          </button>
        </div>
      </div>
      {failure && <p role="alert">{failure}</p>}
      <svg
        ref={svg}
        role="group"
        aria-label="Evidence relationship graph"
        viewBox={[
          bounds.x + pan.x - w / 2,
          bounds.y + pan.y - h / 2,
          w,
          h,
        ].join(" ")}
        onPointerDown={(e) => {
          const id =
            (e.target as Element)
              .closest("[data-node]")
              ?.getAttribute("data-node") || "";
          gesture.current = {
            id,
            x: e.clientX,
            y: e.clientY,
            start: id ? point(id) : pan,
            drag: false,
          };
          if (id || e.target === e.currentTarget)
            e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          const g = gesture.current;
          if (!g) return;
          const k = e.currentTarget.getScreenCTM()?.a || 1,
            dx = e.clientX - g.x,
            dy = e.clientY - g.y;
          if (Math.hypot(dx, dy) < 4 && !g.drag) return;
          g.drag = true;
          if (g.id)
            setMoved((old) => ({
              ...old,
              [g.id]: { x: g.start.x + dx / k, y: g.start.y + dy / k },
            }));
          else setPan({ x: g.start.x - dx / k, y: g.start.y - dy / k });
        }}
        onPointerCancel={() => (gesture.current = null)}
        onPointerUp={(e) => {
          const g = gesture.current;
          gesture.current = null;
          if (g && !g.drag && (g.id || e.target === e.currentTarget))
            choose(g.id);
        }}
      >
        <defs>
          <filter id="halo" x="-150%" y="-150%" width="400%" height="400%">
            <feGaussianBlur stdDeviation="5" />
          </filter>
        </defs>
        {lines.map((e, i) => {
          const from = point(e.source),
            to = point(e.target),
            active = [e.source, e.target].includes(focus),
            path =
              route.includes(e.source) &&
              route.includes(e.target) &&
              Math.abs(route.indexOf(e.source) - route.indexOf(e.target)) === 1;
          return (
            <g
              key={i}
              role="button"
              tabIndex={0}
              aria-label={
                e.source + " " + readable(e.relation) + " " + e.target
              }
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ") {
                  event.preventDefault();
                  inspect(e.records);
                }
              }}
              onClick={() => inspect(e.records)}
              style={{ cursor: "pointer" }}
            >
              <title>{readable(e.relation)}</title>
              <line
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
                stroke={
                  path
                    ? "#f8ae42"
                    : active
                      ? tint("supplier", dark)
                      : dark
                        ? "#8fa1b8"
                        : "#8395a9"
                }
                strokeDasharray={e.confirmed ? undefined : "5 5"}
                strokeOpacity={
                  path || active
                    ? 1
                    : focus
                      ? 0.12
                      : visible.length > 90
                        ? 0.35
                        : 0.55
                }
                strokeWidth={path ? 3 : active ? 1.8 : 1.15}
                vectorEffect="non-scaling-stroke"
              />
              <line
                x1={from.x}
                y1={from.y}
                x2={to.x}
                y2={to.y}
                stroke="transparent"
                strokeWidth={9}
              />
            </g>
          );
        })}
        {visible.map((n) => {
          const p = point(n.id),
            hot = focus === n.id || route.includes(n.id),
            c = tint(n.kind, dark),
            radius = 5 + Math.min(18, Math.sqrt(n.degree) * 2.6),
            matched = n.label.toLowerCase().includes(query.toLowerCase());
          return (
            <g
              data-node={n.id}
              transform={"translate(" + p.x + " " + p.y + ")"}
              key={n.id}
              role="button"
              tabIndex={0}
              aria-label={n.label}
              onKeyDown={(e) => {
                if (e.key === "Enter") choose(n.id);
              }}
              onMouseEnter={() => setHover(n.id)}
              onMouseLeave={() => setHover("")}
              opacity={
                !matched ? 0.08 : focus && !hot && !nearby.has(n.id) ? 0.56 : 1
              }
              style={{ cursor: "grab" }}
            >
              <title>{n.label + " · " + n.kind}</title>
              <circle data-hit="node" r={radius + 6} fill="transparent" />
              {dark && (
                <circle
                  r={radius + (visible.length > 90 ? 8 : 4)}
                  fill={c}
                  opacity={hot ? 0.75 : visible.length > 90 ? 0.29 : 0.35}
                  filter="url(#halo)"
                />
              )}
              {hot && (
                <circle
                  r={radius + 5}
                  fill="none"
                  stroke={c}
                  strokeWidth={1.6}
                />
              )}
              <circle
                data-disc="true"
                r={radius}
                fill={c}
                stroke={dark ? "#e4f5ff" : "white"}
                strokeWidth={hot ? 2 : 1}
              />
              {textPositions.has(n.id) && (
                <text
                  y={textPositions.get(n.id)}
                  textAnchor="middle"
                  fontSize={fontSize}
                  fontFamily="Segoe UI, sans-serif"
                  fontWeight={hot ? 700 : 500}
                  fill={dark ? "#e2eaf4" : "#27364a"}
                  stroke={dark ? "#141820" : "#f8fafc"}
                  strokeWidth="3"
                  paintOrder="stroke"
                >
                  {n.label.length > 24 ? n.label.slice(0, 22) + "…" : n.label}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <div className="atlas-key">
        {Array.from(new Set(visible.map((n) => n.kind))).map((k) => (
          <span key={k}>
            <i style={{ background: tint(k, dark) }} />
            {k}
          </span>
        ))}
        <span>┄ Unconfirmed</span>
        <span>Shift + scroll to zoom</span>
        <button onClick={() => setLocal(!local)} aria-pressed={local}>
          {local ? "Show all" : "Neighbors only"}
        </button>
        <small>
          {visible.length} nodes · {lines.length} links
        </small>
      </div>
      {selected && (
        <div className="atlas-focus">
          {nodes.find((n) => n.id === selected)?.label} ·{" "}
          {
            edges.filter(
              (e) =>
                e.confirmed && (e.source === selected || e.target === selected),
            ).length
          }{" "}
          confirmed links <button onClick={() => choose("")}>Clear</button>
          <div className="atlas-adjacent">
            {edges
              .filter((e) => e.source === selected || e.target === selected)
              .map((e, index) => {
                const other = e.source === selected ? e.target : e.source;
                return (
                  <button key={index} onClick={() => choose(other)}>
                    {readable(e.relation)} ·{" "}
                    {nodes.find((n) => n.id === other)?.label}
                  </button>
                );
              })}
          </div>
        </div>
      )}
    </div>
  );
}
