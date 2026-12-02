import { test, expect } from "@playwright/test";
test("mark, regenerate, explicit choice, replace one segment, export and restore", async ({
  page,
  request,
}) => {
  const headers = { "X-Studio-Client": "web" };
  const runs = await (await request.get("/api/v1/quality/runs")).json();
  const run = runs.find((r: any) => r.repair_fixture);
  expect(run).toBeTruthy();
  const original = await (
    await request.get("/api/v1/projects/" + run.source_project_id)
  ).json();
  await page.goto("/quality?run=" + run.id);
  const panel = page.getByLabel("Listening repair A", { exact: true });
  await panel.locator("summary").first().click();
  await panel.getByLabel("Issue seconds A", { exact: true }).fill("0.05");
  await panel
    .getByLabel("Issue comment A", { exact: true })
    .fill("Synthetic fixture, listening issue");
  await panel
    .getByRole("button", { name: "L\u01b0u d\u1ea5u l\u1ed7i", exact: true })
    .click();
  await expect(panel).toContainText("Synthetic fixture, listening issue");
  await panel
    .getByRole("button", { name: "T\u1ea1o candidate segment", exact: true })
    .click();
  const candidatePanel = page.getByLabel(
    "Listening repair trial-repeat-baseline",
    { exact: true },
  );
  await candidatePanel.waitFor({ state: "attached", timeout: 60000 });
  const card = page.locator("article").filter({ has: candidatePanel });
  await card
    .getByRole("button", { name: "Ch\u1ecdn b\u1ea3n n\u00e0y", exact: true })
    .click();
  await candidatePanel.locator("summary").first().click();
  await candidatePanel
    .getByRole("button", {
      name: "Thay \u0111\u00fang segment b\u1eb1ng b\u1ea3n \u0111\u00e3 ch\u1ecdn",
      exact: true,
    })
    .click();
  await expect(candidatePanel).toContainText("Original version retained.");
  const after = await (
    await request.get("/api/v1/projects/" + run.source_project_id)
  ).json();
  expect(after.segments[0].versions).toHaveLength(2);
  expect(after.segments.slice(1).map((s: any) => s.current.sha256)).toEqual(
    original.segments.slice(1).map((s: any) => s.current.sha256),
  );
  const task = await (
    await request.post(`/api/v1/projects/${after.id}/render`, {
      headers,
      data: { action: "export", request_key: "browser-repair-export" },
    })
  ).json();
  await expect
    .poll(
      async () =>
        (await (await request.get("/api/v1/tasks/" + task.id)).json()).status,
      { timeout: 60000 },
    )
    .toBe("succeeded");
  const exported = await (
    await request.get("/api/v1/projects/" + after.id)
  ).json();
  expect(exported.exports).toHaveLength(1);
  const srt = await request.get(
    `/api/v1/projects/${after.id}/exports/${exported.exports[0].version}/subtitles.srt`,
  );
  expect(srt.status()).toBe(200);
  expect(await srt.text()).toContain(" --> ");
  await page.goto("/projects/" + after.id);
  await page
    .getByRole("button", { name: "Phi\u00ean b\u1ea3n", exact: true })
    .first()
    .click();
  await page
    .getByRole("button", {
      name: "Kh\u00f4i ph\u1ee5c b\u1ea3n n\u00e0y",
      exact: true,
    })
    .last()
    .click();
  await expect
    .poll(
      async () =>
        (await (await request.get("/api/v1/projects/" + after.id)).json())
          .segments[0].current.job_id,
    )
    .toBe(original.segments[0].current.job_id);
  const restored = await (
    await request.get("/api/v1/projects/" + after.id)
  ).json();
  expect(restored.segments[0].versions).toHaveLength(2);
  expect(restored.segments.slice(1).map((s: any) => s.current.sha256)).toEqual(
    original.segments.slice(1).map((s: any) => s.current.sha256),
  );
});
