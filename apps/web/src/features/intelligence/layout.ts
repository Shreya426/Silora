import type { Entity, Edge } from "./types";
export type Point = { x: number; y: number };
export function layout(nodes: Entity[], edges: Edge[]) {
  const points = nodes.map((n, i) => ({
    x: Math.cos(i * 2.4) * Math.sqrt(i + 1) * 40,
    y: Math.sin(i * 2.4) * Math.sqrt(i + 1) * 40,
    dx: 0,
    dy: 0,
    id: n.id,
  }));
  const byId = new Map(points.map((p) => [p.id, p]));
  const links = edges
    .filter((e) => e.confirmed)
    .map((e) => [byId.get(e.source), byId.get(e.target)]);
  // Place highly connected observations apart, then pull their direct
  // neighbours toward them. These centres never change analytical identity.
  const hubs = nodes
    .filter((n) => n.degree >= 8)
    .sort((a, b) => b.degree - a.degree)
    .slice(0, 12);
  const fixed = new Map<string, Point>();
  if (hubs.length >= 3) {
    for (const [i, hub] of hubs.entries()) {
      const angle = (2 * Math.PI * i) / hubs.length - Math.PI / 2;
      fixed.set(hub.id, { x: Math.cos(angle) * 660, y: Math.sin(angle) * 350 });
    }
    for (const [p, q] of links) {
      if (!p || !q) continue;
      const hub = fixed.get(p.id) || fixed.get(q.id);
      if (!hub) continue;
      const member = fixed.has(p.id) ? q : p;
      member.x = hub.x + member.x * 0.28;
      member.y = hub.y + member.y * 0.28;
    }
  }
  const stride = Math.max(1, Math.ceil(points.length / 240));
  for (let tick = 0; tick < 96; tick++) {
    for (let i = 0; i < points.length; i++) {
      const p = points[i];
      p.dx = -p.x * 0.012;
      p.dy = -p.y * 0.012;
      for (let j = tick % stride; j < points.length; j += stride) {
        const q = points[j],
          x = p.x - q.x,
          y = p.y - q.y,
          k = (430 * stride) / (x * x + y * y + 4);
        p.dx += x * k;
        p.dy += y * k;
      }
    }
    for (const [p, q] of links) {
      if (!p || !q) continue;
      const x = p.x - q.x,
        y = p.y - q.y,
        k =
          (1 - 82 / Math.max(1, Math.hypot(x, y))) *
          (fixed.size
            ? fixed.has(p.id) || fixed.has(q.id)
              ? 0.5
              : 0.056
            : 0.14);
      p.dx -= x * k;
      p.dy -= y * k;
      q.dx += x * k;
      q.dy += y * k;
    }
    for (const p of points) {
      const pin = fixed.get(p.id);
      if (pin) {
        p.x = pin.x;
        p.y = pin.y;
        continue;
      }
      const k =
        Math.min(0.65, 14 / Math.max(1, Math.hypot(p.dx, p.dy))) *
        (1 - tick / 105);
      p.x += p.dx * k;
      p.y += p.dy * k;
    }
  }
  const bounds = frame(points);
  const rotate = bounds.height > bounds.width;
  return new Map<string, Point>(
    points.map((p) => [
      p.id,
      rotate ? { x: p.y, y: -p.x } : { x: p.x, y: p.y },
    ]),
  );
}
export function frame(points: Point[]) {
  const xs = points.map((p) => p.x),
    ys = points.map((p) => p.y);
  const x = Math.min(...xs, 0),
    y = Math.min(...ys, 0),
    right = Math.max(...xs, 0),
    bottom = Math.max(...ys, 0);
  return {
    x: (x + right) / 2,
    y: (y + bottom) / 2,
    width: Math.max(360, right - x + 180),
    height: Math.max(260, bottom - y + 120),
  };
}
export async function exportGraph(
  el: SVGSVGElement,
  dark: boolean,
  fictional = false,
) {
  const clone = el.cloneNode(true) as SVGSVGElement;
  clone.setAttribute("width", "2400");
  clone.setAttribute("height", "1600");
  const url = URL.createObjectURL(
    new Blob([new XMLSerializer().serializeToString(clone)], {
      type: "image/svg+xml;charset=utf-8",
    }),
  );
  try {
    const img = new Image();
    img.src = url;
    await img.decode();
    const canvas = document.createElement("canvas");
    canvas.width = 2400;
    canvas.height = 1600;
    const ctx = canvas.getContext("2d")!;
    ctx.fillStyle = dark ? "#141820" : "#f8fafc";
    ctx.fillRect(0, 0, 2400, 1600);
    ctx.drawImage(img, 0, 0);
    if (fictional) {
      ctx.fillStyle = dark ? "white" : "black";
      ctx.font = "32px sans-serif";
      ctx.fillText("Silora · Fictional case study", 36, 1550);
    }
    const link = document.createElement("a");
    link.download = fictional
      ? "fictional-case-relationships.png"
      : "silora-relationships.png";
    link.href = canvas.toDataURL("image/png");
    link.click();
  } finally {
    URL.revokeObjectURL(url);
  }
}

export function labelPositions(
  nodes: Entity[],
  point: (id: string) => Point,
  size: number,
  priority: Set<string>,
) {
  const used: { x: number; y: number; half: number }[] = [];
  const result = new Map<string, number>();
  for (const n of [...nodes].sort(
    (a, b) =>
      Number(priority.has(b.id)) - Number(priority.has(a.id)) ||
      b.degree - a.degree,
  )) {
    const p = point(n.id),
      half = Math.min(24, n.label.length) * size * 0.31 + 5;
    const offset = 5 + Math.min(18, Math.sqrt(n.degree) * 2.6) + size + 5;
    for (const dy of [
      offset,
      -offset + size * 0.6,
      offset + size * 1.5,
      -offset - size,
    ]) {
      const y = p.y + dy;
      if (
        used.some(
          (r) =>
            Math.abs(r.x - p.x) < half + r.half &&
            Math.abs(r.y - y) < size * 1.35,
        )
      )
        continue;
      result.set(n.id, dy);
      used.push({ x: p.x, y, half });
      break;
    }
  }
  return result;
}
