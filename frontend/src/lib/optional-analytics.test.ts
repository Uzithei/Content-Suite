import { tillyAnalyticsConfig } from "./optional-analytics";

it("does not enable tracking without both deployment settings", () => {
  expect(tillyAnalyticsConfig()).toBeNull();
  expect(tillyAnalyticsConfig("demo-site")).toBeNull();
  expect(tillyAnalyticsConfig(undefined, "https://analytics.example.com/script.js")).toBeNull();
});

it("uses the explicitly configured script and website", () => {
  expect(tillyAnalyticsConfig(" demo-site ", " https://analytics.example.com/script.js ")).toEqual({
    websiteId: "demo-site", scriptUrl: "https://analytics.example.com/script.js",
  });
});

it.each(["not a URL", "javascript:alert(1)", "https://user:password@analytics.example.com/script.js"])(
  "does not expose an invalid or credential-bearing script URL: %s", (url) => {
    expect(tillyAnalyticsConfig("demo-site", url)).toBeNull();
  },
);
