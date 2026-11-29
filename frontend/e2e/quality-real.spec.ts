import { test, expect } from "@playwright/test";

test("existing real Ngoc Huyen baseline A/B plays without new synthesis", async ({
  page,
  request,
}) => {
  test.skip(
    !process.env.STUDIO_EXISTING_QUALITY_RUN,
    "Read-only real artifacts opt-in",
  );
  const id = process.env.STUDIO_EXISTING_QUALITY_RUN!;
  const baseline = await (await request.get("/api/v1/quality/config")).json();
  const run = await (await request.get("/api/v1/quality/runs/" + id)).json();
  expect(run.status).toBe("succeeded");
  expect(run.variants.find((v: any) => v.label === "A").export.sha256).toBe(
    baseline.baseline.audio_sha256,
  );
  await page.goto("/quality?run=" + id);
  await expect(
    page.getByRole("heading", { name: "Bản gốc Ngọc Huyền" }),
  ).toBeVisible();
  for (const number of [1, 2]) {
    await page
      .getByRole("button", { name: `Nghe bản ${number}`, exact: true })
      .click();
    await expect
      .poll(() =>
        page.locator("audio").evaluate((e: HTMLAudioElement) => e.readyState),
      )
      .toBeGreaterThan(0);
    expect(
      await page.locator("audio").evaluate((e: HTMLAudioElement) => e.duration),
    ).toBeGreaterThan(250);
  }
  await page.screenshot({
    path: "test-results/quality-real.png",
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
    path: "test-results/quality-real-mobile.png",
    fullPage: true,
  });
});
