import { test, expect } from "@playwright/test";
test("tablet and mobile navigation labels, voice settings and keyboard dismissal", async ({
  page,
}) => {
  for (const width of [900, 390]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto("/create");
    await expect(
      page.getByRole("link", { name: "Thư viện giọng", exact: true }),
    ).toBeVisible();
    await page.getByRole("button", { name: "Mở giọng và cách đọc" }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
    const main = page.getByRole("textbox", { name: "Kịch bản", exact: true });
    expect((await main.boundingBox())!.width).toBeGreaterThan(
      width < 500 ? 250 : 600,
    );
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
  }
});
