import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { ThumbnailCutoutEditor } from "./thumbnail-cutout";

it("supports keyboard tracing, undo and explicit application of a visible shape", () => {
  const apply = vi.fn(); const cancel = vi.fn();
  render(<ThumbnailCutoutEditor url="/demo.jpg" apply={apply} cancel={cancel} />);
  const trace = screen.getByRole("button", { name: /Trace subject outline/ });
  const commit = screen.getByRole("button", { name: "Apply cutout" });
  expect(commit).toBeDisabled();
  fireEvent.click(trace);
  for (let index = 0; index < 10; index++) fireEvent.keyDown(trace, { key: "ArrowRight" });
  fireEvent.click(trace);
  expect(commit).toBeDisabled();
  for (let index = 0; index < 10; index++) fireEvent.keyDown(trace, { key: "ArrowDown" });
  fireEvent.click(trace);
  expect(commit).toBeEnabled();
  fireEvent.click(screen.getByRole("button", { name: "Undo point" }));
  expect(commit).toBeDisabled();
  fireEvent.click(trace); fireEvent.click(commit);
  expect(apply).toHaveBeenCalledWith(expect.objectContaining({ points: expect.arrayContaining([[.5, .5]]), outline: true }));
  expect(apply.mock.calls[0][0].points).toHaveLength(3);
  fireEvent.click(screen.getByRole("button", { name: "Cancel tracing" }));
  expect(cancel).toHaveBeenCalledOnce();
});
