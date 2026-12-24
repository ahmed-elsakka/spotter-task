import { describe, expect, it } from "vitest";
import { riskScore, surroundingNodes } from "./corridorRaster";

const WIND = [25, 35, 45, 55];
const WIND_VERY_HEAVY_LOAD = [25, 35, 35, 45];

describe("riskScore", () => {
  it.each([
    [0, 0],
    [24.9, 0],
    [25, 1],
    [34.9, 1],
    [35, 2],
    [45, 3],
    [55, 4],
    [500, 4],
  ])("puts %d mph in level %d", (mph, level) => {
    expect(Math.floor(riskScore(mph, WIND))).toBe(level);
  });

  it("skips High when the load rule turns it into Severe", () => {
    expect(Math.floor(riskScore(34.9, WIND_VERY_HEAVY_LOAD))).toBe(1);
    expect(Math.floor(riskScore(35, WIND_VERY_HEAVY_LOAD))).toBe(3);
    expect(Math.floor(riskScore(45, WIND_VERY_HEAVY_LOAD))).toBe(4);
  });
});

describe("surroundingNodes", () => {
  const cols = 10;
  it("weights the four nodes around a point", () => {
    const lookup = new Map([[0, 0], [1, 1], [10, 2], [11, 3]]);
    expect(surroundingNodes(0.5, 0.25, cols, lookup)).toEqual({
      nodes: [0, 1, 2, 3],
      weights: [0.375, 0.125, 0.375, 0.125],
    });
  });

  it("ignores missing nodes instead of treating them as calm weather", () => {
    expect(surroundingNodes(0.5, 0.5, cols, new Map([[11, 7]]))?.weights).toEqual([0, 0, 0, 1]);
    expect(surroundingNodes(0.5, 0.5, cols, new Map())).toBeNull();
  });
});
