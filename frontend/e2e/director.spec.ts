import { test, expect } from "@playwright/test";

test("context plan, truthful controls, edited revision, segment regeneration and durable Owner feedback", async ({
  page,
  request,
}) => {
  const headers = { "X-Studio-Client": "web" };
  const created = await request.post("/api/v1/projects", {
    headers,
    data: {
      name: "Director browser fixture",
      text: "Mai nhìn dòng sông. Cô khẽ tự nhủ: ngày mai sẽ tốt hơn.",
      voice_id: "browser-a",
    },
  });
  expect(created.ok()).toBeTruthy();
  const project = await created.json();
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/quality");
  await page
    .getByLabel("Project direction", { exact: true })
    .selectOption(project.id);
  await page
    .getByRole("button", { name: "Phân tích kế hoạch đọc", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Ý định đọc", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Chưa thực hiện được", exact: true }),
  ).toBeVisible();
  await page
    .getByLabel("Cảm xúc dự kiến", { exact: true })
    .selectOption("reflective");
  await page
    .getByRole("button", { name: "Lưu sửa kế hoạch", exact: true })
    .click();
  await expect(page.getByText(/revision 2 ·/)).toBeVisible();
  await page
    .getByRole("button", {
      name: "Áp dụng kế hoạch đã lưu vào project",
      exact: true,
    })
    .click();
  await expect(page.getByText(/Đã áp dụng. Audio cũ/)).toBeVisible();
  await page
    .getByRole("button", { name: "Tạo lại segment này", exact: true })
    .click();
  await expect(
    page.getByRole("button", { name: "Nghe segment hiện tại", exact: true }),
  ).toBeEnabled({ timeout: 60000 });
  await page
    .getByRole("button", { name: "Nghe segment hiện tại", exact: true })
    .click();
  await expect
    .poll(() =>
      page.locator("audio").evaluate((e: HTMLAudioElement) => e.readyState),
    )
    .toBeGreaterThan(0);
  await page
    .getByLabel("Loại lỗi prosody", { exact: true })
    .selectOption("stress");
  await page
    .getByLabel("Feedback prosody", { exact: true })
    .fill(
      "Fixture feedback: nhấn nhá chưa phù hợp; không phải đánh giá giọng thật.",
    );
  await page
    .getByRole("button", { name: "Lưu feedback segment", exact: true })
    .click();
  await expect(page.getByText(/1 feedback đã lưu/)).toBeVisible();
  await page.screenshot({
    path: "test-results/director-desktop.png",
    fullPage: true,
  });
  await page.reload();
  await page
    .getByLabel("Project direction", { exact: true })
    .selectOption(project.id);
  await page
    .getByRole("button", { name: "Mở kế hoạch đang áp dụng", exact: true })
    .click();
  await expect(page.getByText(/1 feedback đã lưu/)).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    )
    .toBe(true);
  await page.screenshot({
    path: "test-results/director-mobile.png",
    fullPage: true,
  });
  expect(errors).toEqual([]);
});

test("Gemini direction uses visible Local fallback for an unapproved story without losing source", async ({
  page,
}) => {
  await page.goto("/quality");
  await page
    .getByLabel("Nội dung quality benchmark", { exact: true })
    .fill("Đây là truyện riêng tư chưa được phép gửi.");
  await page
    .getByLabel("Provider direction", { exact: true })
    .selectOption("gemini");
  await page
    .getByRole("button", { name: "Phân tích kế hoạch đọc", exact: true })
    .click();
  await expect(page.getByText(/Kế hoạch hiện dùng Local/)).toBeVisible();
  await expect(
    page.getByLabel("Nội dung quality benchmark", { exact: true }),
  ).toHaveValue("Đây là truyện riêng tư chưa được phép gửi.");
});

test("manual direction plan import preserves source and rejects a stale hash", async ({
  page,
  request,
}) => {
  const text = "Mai nhìn dòng sông rồi khẽ mỉm cười.";
  const response = await request.post("/api/v1/quality/direction", {
    headers: { "X-Studio-Client": "web" },
    data: { text, voice_id: "browser-a", mode: "local" },
  });
  const plan = await response.json();
  await page.goto("/quality");
  await page
    .getByLabel("Nội dung quality benchmark", { exact: true })
    .fill(text);
  await page
    .getByLabel("Giọng quality benchmark", { exact: true })
    .selectOption("browser-a");
  await page
    .getByLabel("Provider direction", { exact: true })
    .selectOption("manual");
  await page
    .getByLabel("JSON direction", { exact: true })
    .fill(JSON.stringify(plan));
  await page
    .getByRole("button", { name: "Phân tích kế hoạch đọc", exact: true })
    .click();
  await expect(page.getByText(/manual proposal/)).toBeVisible();
  plan.directions.segments[0].original_text_hash = "0".repeat(64);
  await page
    .getByLabel("JSON direction", { exact: true })
    .fill(JSON.stringify(plan));
  await page
    .getByRole("button", { name: "Phân tích kế hoạch đọc", exact: true })
    .click();
  await expect(page.getByRole("alert")).toContainText("hash");
  await expect(
    page.getByLabel("Nội dung quality benchmark", { exact: true }),
  ).toHaveValue(text);
});
