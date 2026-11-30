import { test, expect } from "@playwright/test";

test("compute readiness is honest; prepare, native upload/import and duplicate completion preserve source", async ({
  page,
  request,
}) => {
  const headers = { "X-Studio-Client": "web" };
  const r = await request.post("/api/v1/projects", {
    headers,
    data: {
      name: "Compute UI fixture only",
      text: "Mai nhìn dòng sông và mỉm cười.",
      voice_id: "turbo-ngoc-huyen",
    },
  });
  expect(r.ok()).toBeTruthy();
  const source = await r.json();
  await page.goto("/projects/" + source.id);
  await page
    .getByRole("button", {
      name: "Chuẩn bị gói Kaggle từ project",
      exact: true,
    })
    .click();
  await expect(
    page.getByRole("link", { name: "Tải input ZIP (local)", exact: true }),
  ).toBeVisible();
  const transfer = await page
    .getByLabel("Compute transfer", { exact: true })
    .inputValue();
  const zip = await request.get(`/api/v1/test/compute/${transfer}.zip`);
  expect(zip.ok()).toBeTruthy();
  const buffer = await zip.body();
  await page
    .getByLabel("Import compute bundle", { exact: true })
    .setInputFiles({ name: "result.zip", mimeType: "application/zip", buffer });
  await expect(
    page.getByText(/Đã kiểm tra và import artifact hợp lệ/),
  ).toBeVisible({ timeout: 60000 });
  const state = await (
    await request.get(`/api/v1/compute/transfers/${transfer}`)
  ).json();
  expect(state.status).toBe("completed");
  const cohort = await (
    await request.get(`/api/v1/projects/${state.project_id}`)
  ).json();
  expect(cohort.completed).toBe(cohort.total);
  expect(
    (await (await request.get(`/api/v1/projects/${source.id}`)).json())
      .completed,
  ).toBe(0);
  const duplicate = page.waitForResponse(
    (response) =>
      response.url().endsWith(`/compute/transfers/${transfer}/import`) &&
      response.request().method() === "POST",
  );
  await page
    .getByLabel("Import compute bundle", { exact: true })
    .setInputFiles({ name: "result.zip", mimeType: "application/zip", buffer });
  expect((await duplicate).ok()).toBeTruthy();
  await expect
    .poll(
      async () =>
        (
          await (
            await request.get(`/api/v1/compute/transfers/${transfer}`)
          ).json()
        ).status,
    )
    .toBe("completed");
  const again = await (
    await request.get(`/api/v1/projects/${state.project_id}`)
  ).json();
  expect(again.segments[0].versions.length).toBe(1);
  await page.goto("/settings");
  await expect(
    page.getByRole("heading", { name: "Kaggle · EXPERIMENTAL", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Local GPU · NOT_READY", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Modal · NOT_READY", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Colab · NOT_READY", exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/compute-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    )
    .toBe(true);
  await page.screenshot({
    path: "test-results/compute-mobile.png",
    fullPage: true,
  });
});

test("invalid remote bundle reports failure and does not create audio", async ({
  page,
  request,
}) => {
  const headers = { "X-Studio-Client": "web" };
  const r = await request.post("/api/v1/projects", {
    headers,
    data: {
      name: "Corrupt compute bundle fixture",
      text: "Mai ngắm mưa.",
      voice_id: "turbo-ngoc-huyen",
    },
  });
  const source = await r.json();
  await page.goto(`/projects/${source.id}`);
  await page
    .getByRole("button", {
      name: "Chuẩn bị gói Kaggle từ project",
      exact: true,
    })
    .click();
  await expect(
    page.getByRole("link", { name: "Tải input ZIP (local)", exact: true }),
  ).toBeVisible();
  const key = await page
    .getByLabel("Compute transfer", { exact: true })
    .inputValue();
  await page
    .getByLabel("Import compute bundle", { exact: true })
    .setInputFiles({
      name: "invalid.zip",
      mimeType: "application/zip",
      buffer: Buffer.from("invalid archive"),
    });
  await expect(page.getByRole("alert")).toBeVisible();
  const transfer = await (
    await request.get(`/api/v1/compute/transfers/${key}`)
  ).json();
  expect(transfer.status).toBe("import_failed");
  const p = await (
    await request.get(`/api/v1/projects/${transfer.project_id}`)
  ).json();
  expect(p.completed).toBe(0);
});
