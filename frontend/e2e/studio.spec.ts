import { test, expect } from "@playwright/test";

test("quick create, autosave, playback, edit one paragraph, download and versions", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/create");
  await page.getByRole("button", { name: /Chọn giọng đọc/ }).click();
  const picker = page.getByRole("dialog");
  await picker.getByPlaceholder("Tìm giọng đọc…").fill("kiểm thử A");
  await picker.getByRole("button", { name: "Dùng giọng này" }).click();
  const script = "Buổi sáng, ánh nắng chiếu qua khung cửa. ".repeat(15);
  await page
    .getByRole("textbox", { name: "Kịch bản", exact: true })
    .fill(script);
  await expect(page.getByText("Đã tự lưu", { exact: true })).toBeVisible();
  const draftURL = page.url();
  await page.reload();
  await expect(
    page.getByRole("textbox", { name: "Kịch bản", exact: true }),
  ).toHaveValue(script);
  await page
    .getByRole("button", { name: "Tạo giọng đọc", exact: true })
    .click();
  await expect(page.getByText("Bản thu đã sẵn sàng")).toBeVisible({
    timeout: 60000,
  });
  await page.getByRole("button", { name: "Nghe toàn bài" }).click();
  await expect
    .poll(() =>
      page.locator("audio").evaluate((el: HTMLAudioElement) => el.readyState),
    )
    .toBeGreaterThan(0);
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Tải WAV", exact: true }).click();
  expect((await download).suggestedFilename()).toMatch(/wav$/);
  await page.screenshot({
    path: "test-results/create-desktop.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Mở trình biên tập" }).click();
  await expect(
    page.getByRole("textbox", { name: "Nội dung đoạn 1", exact: true }),
  ).toBeVisible();
  const pid = page.url().split("/").at(-1);
  const before = await (
    await page.request.get(`/api/v1/projects/${pid}`)
  ).json();
  await page
    .getByRole("textbox", { name: "Nội dung đoạn 1", exact: true })
    .fill("Nội dung đoạn đầu đã được chỉnh sửa.");
  await page.getByRole("heading", { name: "Giọng & cách đọc" }).click();
  await expect(
    page.getByRole("button", { name: "Tạo lại", exact: true }).first(),
  ).toBeEnabled();
  await page
    .getByRole("button", { name: "Tạo lại", exact: true })
    .first()
    .click();
  await expect
    .poll(
      async () => {
        const p = await (
          await page.request.get(`/api/v1/projects/${pid}`)
        ).json();
        return p.segments[0].versions.length;
      },
      { timeout: 60000 },
    )
    .toBe(2);
  const after = await (
    await page.request.get(`/api/v1/projects/${pid}`)
  ).json();
  expect(after.segments.slice(1).map((s: any) => s.current.job_id)).toEqual(
    before.segments.slice(1).map((s: any) => s.current.job_id),
  );
  await page.screenshot({
    path: "test-results/editor-desktop.png",
    fullPage: true,
  });
  await page.goto(draftURL);
  await expect(
    page.getByRole("textbox", { name: "Kịch bản", exact: true }),
  ).toHaveValue(script);
  await page
    .getByRole("textbox", { name: "Kịch bản", exact: true })
    .fill(script + "Nội dung mới.");
  await expect(
    page.getByRole("heading", { name: "Bản thu trước khi chỉnh sửa" }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});

test("two tabs preserve conflicting drafts", async ({ page, context }) => {
  await page.goto("/create");
  await page
    .getByRole("textbox", { name: "Kịch bản", exact: true })
    .fill("Bản gốc ở hai tab.");
  await expect(page.getByText("Đã tự lưu", { exact: true })).toBeVisible();
  const other = await context.newPage();
  await other.goto(page.url());
  await expect(
    other.getByRole("textbox", { name: "Kịch bản", exact: true }),
  ).toHaveValue("Bản gốc ở hai tab.");
  await page
    .getByRole("textbox", { name: "Kịch bản", exact: true })
    .fill("Thay đổi tab một.");
  await expect(page.getByText("Đã tự lưu", { exact: true })).toBeVisible();
  await other
    .getByRole("textbox", { name: "Kịch bản", exact: true })
    .fill("Nội dung chưa đồng bộ tab hai.");
  await expect(
    other.getByRole("button", { name: "Giữ nội dung này thành bản nháp mới" }),
  ).toBeVisible();
  await expect(
    other.getByRole("textbox", { name: "Kịch bản", exact: true }),
  ).toHaveValue("Nội dung chưa đồng bộ tab hai.");
  await other
    .getByRole("button", { name: "Giữ nội dung này thành bản nháp mới" })
    .click();
  await expect(
    other.getByRole("textbox", { name: "Kịch bản", exact: true }),
  ).toHaveValue("Nội dung chưa đồng bộ tab hai.");
});

test("library search, favorite, compare same text and CSV", async ({
  page,
}) => {
  await page.goto("/voices");
  await page.getByPlaceholder("Tìm tên giọng…").fill("kiểm thử");
  const card = page.locator("article").filter({
    has: page.getByRole("heading", { name: "Giọng kiểm thử A", exact: true }),
  });
  await expect(card).toBeVisible();
  if (await card.getByRole("button", { name: "Bỏ yêu thích" }).count())
    await card.getByRole("button", { name: "Bỏ yêu thích" }).click();
  await card.getByRole("button", { name: "Yêu thích", exact: true }).click();
  await expect(
    card.getByRole("button", { name: "Bỏ yêu thích" }),
  ).toBeVisible();
  await page.goto("/voices/compare?voices=browser-a,browser-b");
  await page.getByRole("button", { name: "Tạo so sánh", exact: true }).click();
  await expect(
    page.getByRole("link", { name: "Tải bảng so sánh CSV" }),
  ).toBeVisible({ timeout: 60000 });
  await expect(
    page.getByRole("button", { name: "Nghe bản so sánh" }),
  ).toHaveCount(2);
  await page.screenshot({
    path: "test-results/compare-desktop.png",
    fullPage: true,
  });
});

test("dictionary, channel profile and responsive layout", async ({ page }) => {
  await page.goto("/pronunciation");
  await page
    .getByRole("button", { name: "Thêm cách đọc", exact: true })
    .click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Từ trong kịch bản").fill("AVS");
  await dialog.getByLabel("Cách đọc", { exact: true }).fill("ây vi ét");
  await dialog.getByRole("button", { name: "Lưu cách đọc" }).click();
  await page
    .getByRole("textbox", { name: "Văn bản thử phát âm" })
    .fill("Chào AVS.");
  await page.getByRole("button", { name: "Xem nội dung đọc" }).click();
  await expect(page.getByText("Chào ây vi ét.", { exact: true })).toBeVisible();
  await page.goto("/settings");
  await page
    .getByLabel("Tên kênh", { exact: true })
    .fill("Kênh kiểm thử " + Date.now());
  await page
    .getByRole("combobox", { name: "Giọng đọc", exact: true })
    .selectOption("browser-a");
  await page.getByRole("button", { name: "Lưu cấu hình", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("Đã lưu cấu hình");
  await page.setViewportSize({ width: 390, height: 844 });
  for (const route of [
    "/create",
    "/projects",
    "/voices",
    "/pronunciation",
    "/history",
    "/settings",
  ]) {
    await page.goto(route);
    await expect(page.locator("h1")).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
  }
  await page.goto("/create");
  await page.getByRole("button", { name: "Mở giọng và cách đọc" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.getByRole("button", { name: "Đóng", exact: true }).click();
  await page.screenshot({
    path: "test-results/create-mobile.png",
    fullPage: true,
  });
});
