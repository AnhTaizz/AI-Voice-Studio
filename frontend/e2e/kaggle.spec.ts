import { test, expect } from "@playwright/test";

test("MOCK Kaggle controls distinguish auth, one-session reservation and imported audio", async ({
  page,
}) => {
  let submissions = 0;
  const live: any = {
    configured: true,
    authenticated: null,
    ready: false,
    gpu_readiness: "EXPERIMENTAL",
    authorized_smoke: true,
    remaining_sessions: 1,
    session: null,
    local_download_bytes: 0,
  };
  await page.route("**/api/v1/compute", async (route) => {
    await route.fulfill({
      json: { providers: [], transfers: [], kaggle: live },
    });
  });
  await page.route("**/api/v1/compute/kaggle/*", async (route) => {
    const action = new URL(route.request().url()).pathname.split("/").at(-1);
    if (action === "verify") {
      live.authenticated = true;
      live.last_authentication = {
        username: "MOCK-fixture-user",
        quota: {
          total_seconds: 108000,
          used_seconds: 0,
          reserved_seconds: 0,
          pay_to_scale_enabled: false,
        },
      };
    } else if (action === "submit") {
      submissions++;
      live.remaining_sessions = 0;
      live.session = {
        slug: "MOCK-fixture-user/synthetic-smoke",
        version: 1,
        status: "submitted",
      };
    } else if (action === "refresh") {
      live.session.status = "complete";
    } else if (action === "collect") {
      live.session.status = "imported";
      live.session.quality_run_id = "0".repeat(32);
      live.local_download_bytes = 1024;
      live.gpu_readiness = "READY";
    }
    await route.fulfill({ json: { ok: true } });
  });
  await page.goto("/settings");
  const panel = page.getByRole("region", { name: "Kaggle live execution" });
  await panel.getByRole("button", { name: "Xác thực Kaggle & quota" }).click();
  await expect(panel.getByText(/MOCK-fixture-user.*30.00/)).toBeVisible();
  await panel
    .getByRole("button", { name: "Submit smoke GPU miễn phí" })
    .click();
  await expect(
    panel.getByRole("button", { name: "Submit smoke GPU miễn phí" }),
  ).toBeDisabled();
  await panel.getByRole("button", { name: "Cập nhật notebook" }).click();
  await panel
    .getByRole("button", { name: "Tải & import kết quả Kaggle" })
    .click();
  await expect(
    panel.getByRole("heading", { name: "Kaggle GPU · READY" }),
  ).toBeVisible();
  await expect(
    panel.getByRole("link", { name: "Nghe audio GPU trong Quality Lab" }),
  ).toHaveAttribute("href", "/quality?run=" + "0".repeat(32));
  expect(submissions).toBe(1);
});

test("READ ONLY actual imported Kaggle CUDA smoke plays in Quality Lab", async ({
  page,
  request,
}) => {
  test.skip(
    process.env.AVS_KAGGLE_READONLY_BROWSER !== "1",
    "Requires the single completed real smoke; never submits",
  );
  const state = await (await request.get("/api/v1/compute")).json();
  expect(state.kaggle.ready).toBe(true);
  expect(state.kaggle.remaining_sessions).toBe(0);
  expect(state.kaggle.session.status).toBe("imported");
  await page.goto("/settings");
  const panel = page.getByRole("region", { name: "Kaggle live execution" });
  await expect(
    panel.getByRole("button", { name: "Submit smoke GPU miễn phí" }),
  ).toBeDisabled();
  await expect(
    panel.getByRole("heading", { name: "Kaggle GPU · READY" }),
  ).toBeVisible();
  await panel
    .getByRole("link", { name: "Nghe audio GPU trong Quality Lab" })
    .click();
  await page.getByRole("button", { name: "Nghe bản 1", exact: true }).click();
  await expect
    .poll(() =>
      page
        .locator("audio")
        .evaluate((audio: HTMLAudioElement) => audio.readyState),
    )
    .toBeGreaterThan(0);
  expect(
    await page
      .locator("audio")
      .evaluate((audio: HTMLAudioElement) => audio.duration),
  ).toBeGreaterThan(1);
  await page.screenshot({
    path: "test-results/kaggle-real-quality.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    )
    .toBe(true);
  await page.screenshot({
    path: "test-results/kaggle-real-mobile.png",
    fullPage: true,
  });
});
