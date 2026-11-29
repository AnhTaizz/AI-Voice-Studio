import { test, expect } from "@playwright/test";
test("real Nano through deployed browser UI, plus legacy compatibility", async ({
  page,
}) => {
  test.skip(
    process.env.AVS_RUN_REAL_BROWSER !== "1",
    "Opt-in installed models only",
  );
  test.setTimeout(240000);
  await page.goto("/create");
  await page
    .getByRole("button", { name: "Chọn giọng đọc", exact: true })
    .click();
  const picker = page.getByRole("dialog");
  await picker.getByPlaceholder("Tìm giọng đọc…").fill("Minh Quân");
  await picker
    .getByRole("combobox", { name: "Lọc engine" })
    .selectOption("vieneu-nano");
  await picker.getByRole("button", { name: /Dùng giọng này|Đã chọn/ }).click();
  await page
    .getByRole("textbox", { name: "Tên bản thu", exact: true })
    .fill("Kiểm thử giao diện mới · Nano");
  await page
    .getByRole("textbox", { name: "Kịch bản", exact: true })
    .fill(
      "Buổi sáng, ánh nắng nhẹ chiếu qua khung cửa. Cô gái mở cuốn sổ nhỏ và bắt đầu câu chuyện mới.",
    );
  await page
    .getByRole("button", { name: "Tạo giọng đọc", exact: true })
    .click();
  await expect(page.getByText("Bản thu đã sẵn sàng")).toBeVisible({
    timeout: 180000,
  });
  await page.getByRole("button", { name: "Nghe toàn bài" }).click();
  await expect
    .poll(
      () =>
        page.locator("audio").evaluate((el: HTMLAudioElement) => el.duration),
      { timeout: 15000 },
    )
    .toBeGreaterThan(1);
  await page.screenshot({
    path: "test-results/real-nano-desktop.png",
    fullPage: true,
  });
  const config = await (await page.request.get("/config")).json();
  expect(config.components.length).toBeGreaterThan(10);
  const info = await (await page.request.get("/gradio_api/info")).json();
  expect(info.named_endpoints["/production_create"].returns).toHaveLength(4);
});
