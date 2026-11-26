import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it } from "vitest";

import home from "../../messages/en/home.json";
import { invalidSetting, changedSettings, WorkflowAdvancedSettings, type AdvancedValues } from "./workflow-advanced";
import type { WorkflowSetting } from "@/lib/workflows";

const schema: WorkflowSetting[] = [
  { key: "moment_focus_seconds", type: "int", default: null, min: 0, max: 86400 },
  { key: "moment_hook", type: "enum", default: "off", choices: ["off", "brief"] },
  { key: "spoken_moments", type: "bool", default: false },
  { key: "visual_moments", type: "bool", default: false },
  { key: "moment_acceptance", type: "enum", default: "either", choices: ["either", "both"] },
];

function Harness() {
  const [values, setValues] = useState<AdvancedValues>({});
  return <NextIntlClientProvider locale="en" messages={{ home }}>
    <WorkflowAdvancedSettings schema={schema} values={values} onChange={setValues} />
    <output data-testid="settings">{JSON.stringify(changedSettings(schema, values))}</output>
  </NextIntlClientProvider>;
}

describe("gameplay moment controls", () => {
  it("only submits timestamp focus with an enabled detector, including zero", () => {
    render(<Harness />);
    expect(screen.queryByRole("spinbutton", { name: "Focus timestamp (seconds)" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("switch", { name: "Spoken reactions" }));
    fireEvent.change(screen.getByRole("spinbutton", { name: "Focus timestamp (seconds)" }), { target: { value: "50" } });
    expect(JSON.parse(screen.getByTestId("settings").textContent!)).toMatchObject({ moment_focus_seconds: 50 });
    fireEvent.click(screen.getByRole("switch", { name: "Spoken reactions" }));
    expect(screen.getByTestId("settings")).toHaveTextContent("{}");
    expect(invalidSetting(schema, { spoken_moments: false, moment_focus_seconds: 999999 })).toBeNull();
    expect(changedSettings(schema, { spoken_moments: true, moment_focus_seconds: 0 })).toMatchObject({ moment_focus_seconds: 0 });
  });

  it("keeps ordinary highlights by default and only offers agreement with both enabled", () => {
    render(<Harness />);
    expect(screen.getByTestId("settings")).toHaveTextContent("{}");
    expect(screen.queryByRole("combobox", { name: "Accept a moment when" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("switch", { name: "Spoken reactions" }));
    expect(screen.getByTestId("settings")).toHaveTextContent('{"spoken_moments":true}');
    expect(screen.queryByRole("combobox", { name: "Accept a moment when" })).not.toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Opening hook" })).toHaveTextContent("No header");
    fireEvent.click(screen.getByRole("switch", { name: "Visual moments" }));
    expect(screen.getByRole("combobox", { name: "Accept a moment when" })).toBeVisible();
    expect(screen.getByRole("combobox", { name: "Accept a moment when" })).toHaveTextContent("Either detector finds it");
    fireEvent.click(screen.getByRole("button", { name: "Reset to defaults" }));
    expect(screen.getByTestId("settings")).toHaveTextContent("{}");
  });

  it("does not send a stale both rule when a detector is switched off", () => {
    expect(changedSettings(schema, { spoken_moments: true, visual_moments: false, moment_acceptance: "both" }))
      .toEqual({ spoken_moments: true });
    expect(changedSettings(schema, { spoken_moments: true, visual_moments: true, moment_acceptance: "both" }))
      .toEqual({ spoken_moments: true, visual_moments: true, moment_acceptance: "both" });
  });

  it("submits a brief hook only for enabled gameplay detectors", () => {
    expect(changedSettings(schema, { spoken_moments: true, moment_hook: "brief" }))
      .toEqual({ spoken_moments: true, moment_hook: "brief" });
    expect(changedSettings(schema, { moment_hook: "brief" })).toEqual({});
  });
});
