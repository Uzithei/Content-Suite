import { describe, expect, it } from "vitest";
import { momentGeneration, sourcePlaybackUrl, type Moment, type Project, type Recording } from "./creator-projects";

const source: Recording = { id: "source", title: "Demo", url: "https://www.youtube.com/watch?v=demoVideo01", duration: null, notes: "" };
const moment: Moment = { id: "moment", source_id: "source", title: "Crash", start: 395, end: 420, focus: 400, intention: "Keep the joke", evidence: "", status: "accepted", detectors: "both" };
const project = { id: "project", document: { channel: { caption_template: "default" } } } as Project;

describe("project clipping", () => {
  it("uses the reviewed focus and acceptance rule", () => {
    expect(momentGeneration(source, moment, project)).toMatchObject({ project_id: "project", instructions: "Keep the joke", workflow_options: { advanced: { moment_directed: true, moment_focus_seconds: 400, moment_acceptance: "both", spoken_moments: true, visual_moments: true } } });
  });
  it("does not generate a rejected or unexplained moment", () => {
    expect(() => momentGeneration(source, { ...moment, status: "rejected" }, project)).toThrow("Accept");
    expect(() => momentGeneration(source, { ...moment, intention: " " }, project)).toThrow("Describe");
  });
  it("links playback to the original source position", () => {
    expect(sourcePlaybackUrl(source, 395)).toContain("t=395");
    expect(sourcePlaybackUrl({ ...source, url: "javascript:alert(1)" }, 395)).toBe("#");
  });
});
