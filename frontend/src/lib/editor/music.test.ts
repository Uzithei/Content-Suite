import { expect, it } from "vitest";
import { draft } from "./document.test-fixture";
import { musicGain, musicTime, mixMusic } from "./music";
import type { EditDocument } from "./document";

const doc: EditDocument = { ...draft,
  words: [{ id: "speech", start: 1, end: 2, text: "speech", highlight: false }],
  segments: [{ id: "main", start: 0, end: 3 }, { id: "replay", start: 1, end: 2 }],
  music: { track: "a".repeat(64), name: "Demo", duration: 2, offset: .5, volume: .5, loop: true, duck: true, duckVolume: .2, fadeIn: 0, fadeOut: 0 },
};

it("ducks source speech and replay with matching attack/release", () => {
  expect(musicGain(doc, .4)).toBe(.5);
  expect(musicGain(doc, .96)).toBeCloseTo(.3);
  expect(musicGain(doc, 1.5)).toBe(.1);
  expect(musicGain(doc, 2.1)).toBeCloseTo(.3);
  expect(musicGain(doc, 3.5)).toBe(.1);
  expect(musicGain({ ...doc, muted: true }, 1.5)).toBe(.5);
  expect(musicGain(doc, 1.5, false)).toBe(.5);
});

it("loops from the offset and fades a nonlooping track to silence", () => {
  expect(musicTime(doc, 1.6)).toBeCloseTo(.6);
  const finite = { ...doc, music: { ...doc.music!, loop: false, fadeIn: .2, fadeOut: .2 } };
  expect(musicGain(finite, .1, false)).toBeCloseTo(.25);
  expect(musicGain(finite, 1.4, false)).toBeCloseTo(.25);
  expect(musicGain(finite, 1.6, false)).toBe(0);
  expect(musicTime(finite, 1.6)).toBeNull();
  expect(musicTime(doc, 4)).toBeNull();
});

it("adds stereo or mono music in bounded blocks and clamps clipping", () => {
  const music = { sampleRate: 4, numberOfChannels: 2, getChannelData: (channel: number) => new Float32Array(8).fill(channel ? .5 : 1) } as AudioBuffer;
  const mono = new Float32Array(4).fill(.9);
  mixMusic(mono, 1, 4, .1, music, doc, false);
  expect([...mono]).toEqual([1, 1, 1, 1]);
  const stereo = new Float32Array(4);
  mixMusic(stereo, 2, 4, 1.2, music, doc, true);
  expect([...stereo]).toEqual([expect.closeTo(.1), expect.closeTo(.05), expect.closeTo(.1), expect.closeTo(.05)]);
});
