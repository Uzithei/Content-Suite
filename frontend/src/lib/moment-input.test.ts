import { describe, expect, it } from "vitest";
import { momentTimestamp, momentWindow, parseMomentTimestamp } from "./moment-input";

describe("moment timestamp", () => {
  it.each([["6:35", 395], ["1:06:35", 3995], ["00:00", 0], ["395", 395], ["1h6m35s", 3995],
    ["https://youtu.be/demoVideo01?t=395", 395], ["https://www.youtube.com/watch?v=demoVideo01&start=0", 0]])("parses %s", (text, seconds) => {
    expect(parseMomentTimestamp(String(text))).toBe(seconds);
  });
  it.each(["", " ", "6:60", "1:60:01", "-1", "NaN", "1.5", "1:2", "86401", "https://example.com/?t=395", "https://youtu.be/demoVideo01"])("rejects %s", (text) => {
    expect(parseMomentTimestamp(text)).toBeNull();
  });
  it("keeps source context and adapts to source edges and long clips", () => {
    expect(momentWindow(395, "auto", null)).toEqual([365, 455]);
    expect(momentWindow(0, "short", null)).toEqual([0, 90]);
    expect(momentWindow(395, "long", null)).toEqual([335, 485]);
    expect(momentWindow(395, "auto", 410)).toEqual([320, 410]);
    expect(momentWindow(5, "auto", 20)).toEqual([0, 20]);
    expect(momentTimestamp(3995)).toBe("1:06:35");
  });
});
