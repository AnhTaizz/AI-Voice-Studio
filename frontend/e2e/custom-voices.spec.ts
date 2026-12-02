import { test, expect } from "@playwright/test";
import { createHash } from "node:crypto";
function tone() {
  const phase = (Date.now() % 100000) / 10000;
  const rate = 48000,
    n = rate * 4,
    raw = Buffer.alloc(44 + n * 2);
  raw.write("RIFF", 0);
  raw.writeUInt32LE(36 + n * 2, 4);
  raw.write("WAVEfmt ", 8);
  raw.writeUInt32LE(16, 16);
  raw.writeUInt16LE(1, 20);
  raw.writeUInt16LE(1, 22);
  raw.writeUInt32LE(rate, 24);
  raw.writeUInt32LE(rate * 2, 28);
  raw.writeUInt16LE(2, 32);
  raw.writeUInt16LE(16, 34);
  raw.write("data", 36);
  raw.writeUInt32LE(n * 2, 40);
  for (let i = 0; i < n; i++)
    raw.writeInt16LE(Math.round(5000 * Math.sin(i * 0.03 + phase)), 44 + i * 2);
  return raw;
}
test("custom voice real upload, source playback, corpus/reference versions, transcript and archive", async ({
  page,
  request,
}) => {
  const fixtureName = "Browser fixture voice " + Date.now();
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto("/voices");
  await page.getByRole("button", { name: "Add Voice", exact: true }).click();
  const add = page.getByLabel("Thêm custom voice", { exact: true });
  await add.getByLabel("Tên custom voice", { exact: true }).fill(fixtureName);
  await add
    .getByLabel("Người nói / mã người nói", { exact: true })
    .fill("Synthetic test tone, no human voice");
  await add
    .getByLabel("Nguồn audio", { exact: true })
    .fill("Playwright generated tone");
  await add
    .getByLabel("Bằng chứng hoặc phạm vi cho phép", { exact: true })
    .fill(
      "Technical fixture only; no real cloning, commercial or training approval",
    );
  const create = add.getByRole("button", { name: "Tạo hồ sơ giọng" });
  await expect(create).toBeDisabled();
  await add.getByRole("checkbox").nth(0).check();
  await add.getByRole("checkbox").nth(1).check();
  await create.click();
  const details = page.getByLabel("Chi tiết custom voice", { exact: true });
  await expect(
    details.getByRole("heading", {
      name: fixtureName,
      exact: true,
    }),
  ).toBeVisible();
  const raw = tone();
  await details
    .getByLabel("Upload audio giọng")
    .setInputFiles({ name: "test.wav", mimeType: "audio/wav", buffer: raw });
  const uploaded = page.waitForResponse(
    (r) =>
      r.url().includes("/audio?filename=") && r.request().method() === "POST",
  );
  await details
    .getByRole("button", { name: "Import audio", exact: true })
    .click();
  const upload = await uploaded;
  expect(upload.status()).toBe(201);
  const audio = await upload.json();
  expect(audio.source_sha256).toBe(
    createHash("sha256").update(raw).digest("hex"),
  );
  await expect(details.locator("audio").first()).toHaveAttribute(
    "src",
    new RegExp(audio.id),
  );
  await expect
    .poll(() =>
      details
        .locator("audio")
        .first()
        .evaluate((a: HTMLAudioElement) => a.readyState),
    )
    .toBeGreaterThan(0);
  const rawResponse = await request.get(
    (await details
      .getByRole("link", { name: "Tải raw gốc" })
      .getAttribute("href")) || "",
  );
  expect((await rawResponse.body()).equals(raw)).toBe(true);
  await details.getByLabel("Bắt đầu (giây)", { exact: true }).fill("0");
  await details.getByLabel("Kết thúc (giây)", { exact: true }).fill("3");
  await details
    .getByLabel("Transcript thủ công", { exact: true })
    .fill("Manual fixture transcript");
  await details
    .getByRole("button", { name: "Lưu reference mới (3–8 giây)", exact: true })
    .click();
  await expect(
    details.getByRole("heading", { name: "Reference r0001", exact: true }),
  ).toBeVisible();
  await details
    .getByRole("button", { name: "Thêm clip vào corpus", exact: true })
    .click();
  await expect(
    details.getByLabel("Transcript clip", { exact: true }),
  ).toHaveValue("Manual fixture transcript", { timeout: 30000 });
  await details
    .getByLabel("Transcript clip", { exact: true })
    .fill("Edited fixture transcript");
  await details
    .getByRole("button", { name: "Lưu transcript clip", exact: true })
    .click();
  await details.getByLabel("Clip language", { exact: true }).fill("en");
  await details
    .getByRole("button", { name: /transcript clip$/ })
    .last()
    .click();
  await expect(details.getByLabel("Corpus statistics")).toContainText(
    "CORPUS_REVIEWED_TRAINING_PENDING",
  );
  const clipAudio = details.getByLabel("Corpus clip audio");
  await expect
    .poll(() => clipAudio.evaluate((a: HTMLAudioElement) => a.readyState))
    .toBeGreaterThan(0);
  const clipResponse = await request.get(
    (await clipAudio.getAttribute("src")) || "",
  );
  expect(clipResponse.status()).toBe(200);
  const freeze = page.waitForResponse(
    (r) => r.url().endsWith("/datasets") && r.request().method() === "POST",
  );
  await details
    .getByRole("button", { name: "Đóng băng snapshot corpus", exact: true })
    .click();
  expect((await freeze).status()).toBe(201);
  await expect(details.getByRole("link", { name: /^Dataset / })).toHaveCount(1);
  // Missing real enrollment assets must produce an explicit failure and no enrollment/approval.
  await details
    .getByRole("button", { name: "Sinh preview r0001", exact: true })
    .click();
  await expect(details.getByRole("status")).toContainText("failed", {
    timeout: 30000,
  });
  await expect(page.getByRole("alert")).toContainText(
    /BLOCKED_BACKEND|Engine Python/,
  );
  await expect(
    details.getByRole("button", { name: /đăng ký sử dụng/ }),
  ).toHaveCount(0);
  await page.reload();
  await page.getByRole("button", { name: "My Voices", exact: true }).click();
  await page
    .getByRole("button", { name: "Voice Details", exact: true })
    .first()
    .click();
  await expect(
    details.getByLabel("Transcript clip", { exact: true }),
  ).toHaveValue("Edited fixture transcript");
  await expect(
    details.getByRole("heading", { name: "Reference r0001", exact: true }),
  ).toBeVisible();
  await expect(
    details.getByLabel("Clip language", { exact: true }),
  ).toHaveValue("en");
  await page.screenshot({
    path: "test-results/custom-voice-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    )
    .toBe(true);
  await page.screenshot({
    path: "test-results/custom-voice-mobile.png",
    fullPage: true,
  });
  await details.getByText("Tên, mô tả và phân nhóm", { exact: true }).click();
  await details
    .getByRole("button", { name: "Archive giọng", exact: true })
    .click();
  await page.getByRole("button", { name: "Archive", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: fixtureName, exact: true }),
  ).toBeVisible();
  expect(errors).toEqual([]);
});
