import { test, expect } from "@playwright/test";

test("existing live Gemini result is reused in Pronunciation Lab without another inference", async ({
  page,
  request,
}) => {
  test.skip(
    process.env.AVS_GEMINI_READONLY_BROWSER !== "1",
    "Existing live sample cache only",
  );
  await page.goto("/settings");
  const provider = page
    .getByRole("heading", { name: "Gemini API", exact: true })
    .locator("..");
  await expect(provider.getByText("Configured", { exact: true })).toBeVisible();
  const states = await (await request.get("/api/v1/provider-status")).json();
  const state = states.providers.find((v: any) => v.id === "gemini");
  await expect(
    provider.getByText(
      `Authenticated: ${state.authenticated === null ? "Not checked" : state.authenticated ? "Yes" : "No"} · Ready: ${state.ready ? "Yes" : "No"}`,
    ),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/gemini-settings-live.png",
    fullPage: true,
  });
  await page.goto("/pronunciation/lab");
  await page.getByLabel("Nguồn text intelligence").selectOption("gemini");
  await page.getByRole("button", { name: "Dùng câu smoke Gemini" }).click();
  await page
    .getByRole("button", { name: "Phát hiện tên / kiểm tra JSON" })
    .click();
  const diagnostics = page
    .getByRole("heading", { name: "Gemini diagnostics" })
    .locator("..");
  await expect(diagnostics.getByText(/Cache hit · requests 0/)).toBeVisible({
    timeout: 30000,
  });
  await expect(
    page.getByRole("heading", { name: "Touya", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /Lời thoại, suy nghĩ và lời dẫn/ }),
  ).toBeVisible();
  await expect(
    page.getByText(/Chưa được model gắn nhãn/).first(),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/gemini-lab-live.png",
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
    path: "test-results/gemini-lab-mobile.png",
    fullPage: true,
  });
});
