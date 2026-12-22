import { expect, it } from "vitest";
import { layout, frame } from "./layout";
import type { Entity, Edge } from "./types";
it("positions distinct nodes deterministically without mutating the graph", () => {
  const nodes = ["a", "b", "c"].map((id) => ({ id }) as Entity);
  const links = [{ source: "a", target: "b", confirmed: true } as Edge];
  const points = layout(nodes, links);
  expect(points).toEqual(layout(nodes, links));
  expect(points.get("a")).not.toEqual(points.get("b"));
  expect(nodes[0]).toEqual({ id: "a" });
  expect(frame([...points.values()]).width).toBeGreaterThan(0);
});
