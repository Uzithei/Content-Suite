import { expect, it } from "vitest";
import { draft } from "./document.test-fixture";
import { editDuration, mappedWords } from "./document";
import { framingAt, insertReplay, pixelRegion, sourceTimeAt, updateRegion } from "./gaming";

it("inserts an immediate replay and then resumes with timed captions and zooms", () => {
  const original = { ...draft, zooms: [{ id: "zoom", start: 1, end: 1.5, zoom: 2, x: .2, y: .4 }] };
  const doc = insertReplay(original, 0, 1, 1.5);
  expect(doc.segments.map(cut => [cut.start, cut.end])).toEqual([[0, 1.5], [1, 1.5], [1.5, 3]]);
  expect(editDuration(doc)).toBe(3.5);
  expect(sourceTimeAt(doc, 1.75)).toBe(1.25);
  expect(framingAt(doc, 1.75).zoom).toBe(2);
  expect(framingAt(doc, 2).zoom).toBe(1);
  expect(mappedWords(doc).filter(word => word.text === "world").map(word => word.start)).toEqual([1, 1.5]);
  expect(original.segments).toHaveLength(1);
});

it("keeps frame regions within bounds and quantizes matching export pixels", () => {
  const region = updateRegion({ x: .8, y: .8, width: .2, height: .2 }, "width", .6);
  expect(region.x).toBe(.4);
  expect(pixelRegion({ x: .65, y: .05, width: .3, height: .3 }, 320, 180)).toEqual({ x: 208, y: 8, width: 96, height: 54 });
});

it("rejects empty replays and does not discard footage at the end of a cut", () => {
  expect(insertReplay(draft, 0, 1, 1)).toBe(draft);
  expect(insertReplay(draft, 0, NaN, 1)).toBe(draft);
  const doc = insertReplay(draft, 0, 2, 3);
  expect(doc.segments.map(cut => [cut.start, cut.end])).toEqual([[0, 3], [2, 3]]);
  expect(editDuration(doc)).toBe(4);
});
