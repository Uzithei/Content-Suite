import { expect, test } from "@playwright/test";
import type { Project } from "../src/lib/creator-projects";

test.use({ video: "on" });

for (const width of [390, 1440]) {
  test(`project keeps a recording, reviewed moment and idea at ${width}px`, async ({ page }, info) => {
    await page.setViewportSize({ width, height: 1000 });
    await page.route("**/api/**", route => route.fulfill({ json: {} }));
    await page.route("**/api/auth/get-session**", route => route.fulfill({ json: {
      session: { id: "demo-session", userId: "demo-user", expiresAt: "2099-01-01T00:00:00Z" },
      user: { id: "demo-user", name: "Demo", email: "demo@example.com", emailVerified: true },
    } }));
    await page.route("**/api/tasks/billing-summary", route => route.fulfill({ json: { monetization_enabled: false } }));
    await page.route("**/api/announcements**", route => route.fulfill({ json: { announcements: [] } }));
    let project: Project = { id: "demo-project", revision: 1, created_at: "2026-01-01T00:00:00Z", updated_at: "2026-01-01T00:00:00Z", document: { version: 1, title: "Demo", notes: "", sources: [], moments: [], ideas: [], publications: [], task_ids: [], channel: { name: "", language: "auto", glossary: {}, caption_template: "default", brand_color: "#f97316" } } };
    let conflict = false;
    await page.route(/\/api\/projects(?:\/.*)?$/, async route => {
      const url = new URL(route.request().url());
      if (url.pathname.endsWith("/thumbnail")) return route.fulfill({ contentType: "image/svg+xml", body: '<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720"><rect width="1280" height="720" fill="#123"/><rect x="100" y="100" width="300" height="400" fill="#f73"/></svg>' });
      if (url.pathname.endsWith("/presets/all")) return route.fulfill({ json: route.request().method() === "POST" ? { id: "demo-preset", name: "Demo gaming", profile: route.request().postDataJSON() } : { presets: [] } });
      if (url.pathname.endsWith("/clips")) return route.fulfill({ json: { clips: [{ id: "demo-clip", task_id: "demo-task", title: "Demo reaction", text: "What a jump!", duration: 20, exports: [] }] } });
      if (url.pathname.endsWith("/generations")) return route.fulfill({ json: { tasks: [] } });
      if (url.pathname.endsWith("/reviews")) return route.fulfill({ json: { reviews: [] } });
      if (route.request().method() === "POST") {
        project.document = { ...project.document, ...route.request().postDataJSON() };
        return route.fulfill({ status: 201, json: project });
      }
      if (route.request().method() === "PUT") {
        if (conflict) return route.fulfill({ status: 409, json: { detail: "This project changed in another tab. Reload before saving." } });
        project = { ...project, revision: project.revision + 1, document: route.request().postDataJSON().document };
        return route.fulfill({ json: project });
      }
      return route.fulfill({ json: url.pathname === "/api/projects" ? { projects: [] } : project });
    });
    const submitted: Record<string, unknown>[] = [];
    await page.route("**/api/tasks/create", route => { submitted.push(route.request().postDataJSON()); project.document.task_ids = ["demo-task"]; return route.fulfill({ json: { task_id: "demo-task" } }); });
    const section = async (name: string) => width < 640 ? page.getByRole("combobox", { name: "Project section", exact: true }).selectOption(name.toLowerCase()) : page.getByRole("button", { name, exact: true }).click();
    await page.goto("/projects");
    await page.getByLabel("Start a project", { exact: true }).fill("Friday GTA highlights");
    await page.getByRole("button", { name: "Create project", exact: true }).click();
    await expect(page.getByRole("heading", { name: "Friday GTA highlights", exact: true })).toBeVisible();
    await section("Sources");
    await page.getByLabel("Recording name", { exact: true }).fill("Friday stream");
    await page.getByLabel("Video URL", { exact: true }).fill("https://www.youtube.com/watch?v=demoVideo01");
    await page.getByRole("button", { name: "Add recording", exact: true }).click();
    await section("Moments");
    await page.getByLabel("Moment name", { exact: true }).fill("The unexpected crash");
    await page.getByLabel("Moment start", { exact: true }).fill("6:25");
    await page.getByLabel("Moment end", { exact: true }).fill("6:55");
    await page.getByLabel("Reel intention", { exact: true }).fill("Keep the crash, joke, and laughter.");
    await page.getByRole("button", { name: "Bookmark moment", exact: true }).click();
    await expect(page.getByRole("button", { name: "Make reel", exact: true })).toBeDisabled();
    await page.getByRole("button", { name: "Accept", exact: true }).click();
    await page.getByRole("button", { name: "Save changes", exact: true }).click();
    await expect(page.getByRole("status")).toContainText("Project saved");
    await page.screenshot({ path: info.outputPath("project-moments.png"), fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.reload();
    await section("Moments");
    await expect(page.getByRole("heading", { name: "The unexpected crash", exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Make reel", exact: true }).click();
    await expect.poll(() => submitted.length).toBe(1);
    expect(submitted[0]).toMatchObject({ project_id: "demo-project", instructions: "Keep the crash, joke, and laughter.", workflow_options: { advanced: { moment_focus_seconds: 385, moment_directed: true } } });
    await expect(page.getByRole("status")).toContainText("Reel queued");
    await section("Planning");
    await page.getByLabel("New idea", { exact: true }).fill("Best fails of the week");
    await page.getByRole("button", { name: "Add idea", exact: true }).click();
    await page.getByRole("textbox", { name: "Outline / script", exact: true }).fill("Open with the crash. Show the setup. End on the reaction.");
    await page.getByLabel("Stage for Best fails of the week", { exact: true }).selectOption("planned");
    conflict = true;
    await page.getByRole("button", { name: "Save changes", exact: true }).click();
    await expect(page.getByRole("alert").filter({ hasText: "changed in another tab" })).toBeVisible();
    await expect(page.getByRole("textbox", { name: "Outline / script", exact: true })).toHaveValue("Open with the crash. Show the setup. End on the reaction.");
    conflict = false;
    await page.getByRole("button", { name: "Save changes", exact: true }).click();
    await expect(page.getByRole("status")).toContainText("Project saved");
    await page.screenshot({ path: info.outputPath("project-planning.png"), fullPage: true });
    await section("Channel");
    await page.getByLabel("Channel preset name", { exact: true }).fill("Demo gaming");
    await page.getByLabel("Spoken language", { exact: true }).selectOption("hi");
    await page.getByLabel("Default cover template", { exact: true }).selectOption("split");
    await page.getByLabel("Recognized as", { exact: true }).fill("zeram");
    await page.getByLabel("Replace with", { exact: true }).fill("Zerum");
    await page.getByRole("button", { name: "Add correction", exact: true }).click();
    await page.getByRole("button", { name: "Save changes", exact: true }).click();
    await expect(page.getByText("zeram → Zerum", { exact: false })).toBeVisible();
    await page.reload();
    await section("Channel");
    await expect(page.getByLabel("Spoken language", { exact: true })).toHaveValue("hi");
    await page.screenshot({ path: info.outputPath("project-speech-language.png"), fullPage: true });
    await section("Publishing");
    await page.getByLabel("New publication title", { exact: true }).fill("What a jump");
    await page.getByRole("button", { name: "Plan upload", exact: true }).click();
    await page.getByRole("combobox", { name: "Video clip", exact: true }).selectOption("demo-clip");
    await page.getByText("Thumbnail studio", { exact: true }).click();
    await expect(page.getByLabel("Cover template", { exact: true })).toHaveValue("split");
    await page.getByLabel("Thumbnail text", { exact: true }).fill("WAIT FOR IT");
    await page.getByRole("button", { name: "Cut out a subject", exact: true }).click();
    const trace = page.getByRole("button", { name: /Trace subject outline/ });
    await expect(trace).toBeVisible();
    const box = (await trace.boundingBox())!;
    for (const [x, y] of [[.1, .1], [.35, .1], [.35, .7], [.1, .7]]) await trace.click({ position: { x: box.width*x, y: box.height*y } });
    await page.getByRole("button", { name: "Apply cutout", exact: true }).click();
    await page.getByRole("button", { name: "Preview thumbnail", exact: true }).click();
    await expect(page.getByRole("img", { name: "Thumbnail preview for What a jump", exact: true })).toBeVisible();
    expect(project.document.publications[0].thumbnail.cutout?.points).toHaveLength(4);
    await page.screenshot({ path: info.outputPath("thumbnail-studio.png"), fullPage: true });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    await page.getByLabel("Planned publish time (your timezone)", { exact: true }).fill("2026-12-01T16:00");
    await page.getByRole("combobox", { name: "Publication status", exact: true }).selectOption("ready");
    await page.getByRole("button", { name: "Save changes", exact: true }).click();
    await page.getByRole("button", { name: "Show calendar", exact: true }).click();
    await expect(page.getByRole("button", { name: /What a jump/ })).toContainText("ready");
    await section("Results");
    await page.getByText("Record results: What a jump", { exact: true }).click();
    await page.getByLabel("Views", { exact: true }).fill("1200");
    await page.getByLabel("Likes", { exact: true }).fill("85");
    await page.getByLabel("Comments", { exact: true }).fill("12");
    await page.getByRole("button", { name: "Save changes", exact: true }).click();
    await expect(page.getByRole("cell", { name: "8.1%", exact: true })).toBeVisible();
    await page.screenshot({ path: info.outputPath("project-results.png"), fullPage: true });

  });
}
