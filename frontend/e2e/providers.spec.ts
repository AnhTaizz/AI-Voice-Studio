import { test, expect } from "@playwright/test";

test("configured/authenticated/ready are distinct and smoke is an explicit action", async ({
  page,
}) => {
  let calls = 0,
    ready = false;
  await page.route("**/api/v1/provider-status", (route) =>
    route.fulfill({
      json: {
        providers: [
          {
            id: "gemini",
            label: "Gemini API",
            configured: true,
            authenticated: ready ? true : null,
            ready,
            reason: ready ? "ready" : "smoke_not_verified",
            model: "fixture-model",
          },
        ],
      },
    }),
  );
  await page.route("**/api/v1/providers/gemini/smoke", (route) => {
    calls++;
    ready = true;
    return route.fulfill({
      json: {
        usage: {
          cache_hit: false,
          inference_requests: 1,
          total_tokens: 550,
          latency_seconds: 0.2,
          schema_valid: true,
        },
      },
    });
  });
  await page.goto("/settings");
  const card = page
    .getByRole("heading", { name: "Gemini API", exact: true })
    .locator("..");
  await expect(card.getByText("Configured", { exact: true })).toBeVisible();
  await expect(
    card.getByText("Authenticated: Not checked · Ready: No"),
  ).toBeVisible();
  expect(calls).toBe(0);
  await page.getByRole("button", { name: "Chạy Gemini smoke mẫu" }).click();
  await expect(card.getByText("Authenticated: Yes · Ready: Yes")).toBeVisible();
  expect(calls).toBe(1);
  await expect(page.locator('input[type="password"]')).toHaveCount(0);
  await page.screenshot({
    path: "test-results/providers-settings.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect
    .poll(() =>
      page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    )
    .toBe(true);
  await page.screenshot({
    path: "test-results/providers-mobile.png",
    fullPage: true,
  });
});

test("quota failure retains script and permits explicit local continuation", async ({
  page,
}) => {
  let externalAttempts = 0;
  await page.route("**/api/v1/quality/config", async (route) => {
    const response = await route.fetch();
    const config = await response.json();
    config.providers.find((p: any) => p.id === "gemini").available = true;
    await route.fulfill({ json: config });
  });
  await page.route("**/api/v1/intelligence/analyze", async (route) => {
    const data = route.request().postDataJSON();
    if (data.mode === "gemini") {
      externalAttempts++;
      await route.fulfill({
        status: 429,
        json: { message: "Gemini hết quota; dùng Local/JSON." },
      });
    } else await route.continue();
  });
  await page.goto("/pronunciation/lab");
  const script = page.getByLabel("Kịch bản pronunciation lab");
  const original = await script.inputValue();
  await page.getByLabel("Nguồn text intelligence").selectOption("gemini");
  expect(externalAttempts).toBe(0);
  await page
    .getByRole("button", { name: "Phát hiện tên / kiểm tra JSON" })
    .click();
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(script).toHaveValue(original);
  expect(externalAttempts).toBe(1);
  await page.getByRole("button", { name: "Tiếp tục bằng Local" }).click();
  await expect(script).toHaveValue(original);
  await page
    .getByRole("button", { name: "Phát hiện tên / kiểm tra JSON" })
    .click();
  await expect(
    page.getByRole("heading", { name: "Touya", exact: true }),
  ).toBeVisible();
  expect(externalAttempts).toBe(1);
});
