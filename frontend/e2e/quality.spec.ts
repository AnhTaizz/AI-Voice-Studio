import { test, expect } from "@playwright/test";

test("pronunciation candidates, explicit approval, scoped diff, and immutable audio A/B", async ({
  page,
  request,
}) => {
  const headers = { "X-Studio-Client": "web" };
  const created = await request.post("/api/v1/projects", {
    headers,
    data: {
      name: "Quality browser fixture",
      text: "Touya bước vào thư viện. Mọi người cùng chờ. ".repeat(3),
      voice_id: "browser-a",
    },
  });
  const project = await created.json();
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/pronunciation/lab?project=" + project.id);
  await expect(
    page.getByRole("heading", { name: "Pronunciation Lab", exact: true }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Phát hiện tên / kiểm tra JSON" })
    .click();
  const card = page
    .locator("article")
    .filter({ has: page.getByRole("heading", { name: "Touya", exact: true }) });
  await expect(card).toBeVisible();
  await card.getByRole("button", { name: "Nghe trong câu" }).nth(1).click();
  await expect
    .poll(() =>
      page.locator("audio").evaluate((e: HTMLAudioElement) => e.readyState),
    )
    .toBeGreaterThan(0);
  await card.getByRole("button", { name: "Duyệt cách đọc này" }).nth(1).click();
  await expect(card.getByText("Đã chọn: Tô-ya")).toBeVisible();
  await page.getByRole("button", { name: "Xem diff áp dụng từ điển" }).click();
  await expect(page.getByText(/đoạn thay đổi/)).toBeVisible();
  await page.getByRole("button", { name: "Áp dụng diff đã kiểm tra" }).click();
  await expect(page.getByText(/Đã áp dụng cho/)).toBeVisible();
  await page.getByRole("link", { name: "Mở trình biên tập" }).click();
  await page.getByRole("button", { name: "Tạo toàn bài", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Bản xuất gần nhất" }),
  ).toBeVisible({ timeout: 60000 });
  await page.getByRole("button", { name: "Nghe A/B khoảng nghỉ" }).click();
  await expect(page).toHaveURL(/quality\?run=/);
  await expect(
    page.getByRole("button", { name: "Nghe bản 1", exact: true }),
  ).toBeEnabled({ timeout: 60000 });
  await expect(
    page.getByRole("button", { name: "Nghe bản 2", exact: true }),
  ).toBeEnabled({ timeout: 60000 });
  await page.getByRole("button", { name: "Xáo trộn", exact: true }).click();
  await page.getByRole("button", { name: "Nghe bản 1", exact: true }).click();
  await expect
    .poll(() =>
      page.locator("audio").evaluate((e: HTMLAudioElement) => e.readyState),
    )
    .toBeGreaterThan(0);
  // A listening mark is independent of choosing a winning variant and survives reload.
  const runId = new URL(page.url()).searchParams.get("run")!;
  const runBefore = await (
    await request.get(`/api/v1/quality/runs/${runId}`)
  ).json();
  const first = page.getByLabel(
    `Listening repair ${runBefore.variants[0].label}`,
    { exact: true },
  );
  await first.locator("summary").first().click();
  await first
    .getByLabel(`Issue seconds ${runBefore.variants[0].label}`, { exact: true })
    .fill("0.05");
  await first
    .getByLabel(`Issue comment ${runBefore.variants[0].label}`, { exact: true })
    .fill("Synthetic fixture timestamp feedback");
  await first
    .getByRole("button", { name: "L\u01b0u d\u1ea5u l\u1ed7i", exact: true })
    .click();
  await expect(first).toContainText("Synthetic fixture timestamp feedback");
  await page.reload();
  const reloaded = page.getByLabel(
    `Listening repair ${runBefore.variants[0].label}`,
    { exact: true },
  );
  await reloaded.locator("summary").first().click();
  await expect(reloaded).toContainText("Synthetic fixture timestamp feedback");
  await reloaded.getByRole("button", { name: /^0.05 s/ }).click();
  const runAfter = await (
    await request.get(`/api/v1/quality/runs/${runId}`)
  ).json();
  expect(runAfter.owner_review).toEqual(runBefore.owner_review);
  expect(runAfter.variants.map((v: any) => v.export.sha256)).toEqual(
    runBefore.variants.map((v: any) => v.export.sha256),
  );
  await page.screenshot({
    path: "test-results/quality-desktop.png",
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
    path: "test-results/quality-mobile.png",
    fullPage: true,
  });
  expect(errors).toEqual([]);
});

test("manual JSON rejects approval and disabled live modes stay unavailable", async ({
  page,
}) => {
  await page.goto("/pronunciation/lab");
  await page.getByLabel("Nguồn text intelligence").selectOption("manual");
  await page.getByLabel("JSON pronunciation thủ công").fill(
    JSON.stringify({
      schema_version: 1,
      names: [],
      suggestions: [],
      command: "run me",
    }),
  );
  await page
    .getByRole("button", { name: "Phát hiện tên / kiểm tra JSON" })
    .click();
  await expect(page.getByRole("alert")).toBeVisible();
  await expect(page.locator('option[value="gemini"]')).toBeDisabled();
  await expect(page.locator('option[value="cli"]')).toBeDisabled();
});
