import { test, expect } from "@playwright/test";
import { createHash } from "node:crypto";

function recording() {
  const phase = (Date.now() % 100000) / 10000;
  const rate = 48000,
    n = Math.round(rate * 4.6),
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
    raw.writeInt16LE(
      i >= rate * 2 && i < rate * 2.6
        ? 0
        : Math.round(5000 * Math.sin(i * 0.037 + phase)),
      44 + i * 2,
    );
  return raw;
}

test("bulk dedup, editable silence cuts, reviewed export, and immutable recut", async ({
  page,
  request,
}) => {
  const name = "Corpus technical fixture " + Date.now();
  const result = await request.post("/api/v1/custom-voices", {
    headers: { "X-Studio-Client": "web" },
    data: {
      name,
      rights: {
        source: "Generated nonhuman WAV",
        speaker: "synthetic-corpus-fixture",
        evidence: "Engineering only, no human or training claim",
        store: true,
        clone: true,
        training: false,
        commercial: false,
      },
    },
  });
  expect(result.status()).toBe(201);
  const profile = await result.json();
  await page.goto("/voices");
  await page.getByRole("button", { name: "My Voices", exact: true }).click();
  const card = page
    .locator("article")
    .filter({ has: page.getByRole("heading", { name, exact: true }) });
  await card
    .getByRole("button", { name: "Voice Details", exact: true })
    .click();
  const details = page.getByLabel("Chi ti\u1ebft custom voice", {
    exact: true,
  });
  await expect(
    details.getByRole("region", {
      name: "Local speech recognition",
      exact: true,
    }),
  ).toHaveCount(1);
  const raw = recording();
  await details
    .getByLabel("Upload audio gi\u1ecdng", { exact: true })
    .setInputFiles([
      { name: "recording.wav", mimeType: "audio/wav", buffer: raw },
      { name: "duplicate.wav", mimeType: "audio/wav", buffer: raw },
    ]);
  await details
    .getByRole("button", { name: "Import audio", exact: true })
    .click();
  await expect(details.getByLabel("Import results")).toContainText(
    "DUPLICATE_SKIPPED",
  );
  await expect(
    details.getByLabel("Audio ngu\u1ed3n", { exact: true }).locator("option"),
  ).toHaveCount(2);
  await details
    .getByRole("button", {
      name: "\u0110\u1ec1 xu\u1ea5t ph\u00e2n \u0111o\u1ea1n",
      exact: true,
    })
    .click();
  await expect(
    details.getByLabel("Suggested clip 1", { exact: true }),
  ).toBeVisible();
  await details.getByLabel("Suggested start 1", { exact: true }).fill("0.05");
  await details
    .getByRole("button", {
      name: "L\u01b0u c\u00e1c clip \u0111\u00e3 ch\u1ecdn",
      exact: true,
    })
    .click();
  await expect(
    details.getByLabel("Transcript clip", { exact: true }),
  ).toHaveCount(2);
  const editors = details
    .locator("article")
    .filter({ has: page.getByLabel("Transcript clip", { exact: true }) });
  for (let i = 0; i < 2; i++) {
    const editor = editors.nth(i);
    await editor
      .getByLabel("Transcript clip", { exact: true })
      .fill("Manual corpus transcript " + i);
    await editor
      .getByLabel("Clip language", { exact: true })
      .fill(i === 0 ? "vi" : "ja");
    await editor
      .getByRole("button", {
        name: "T\u00f4i \u0111\u00e3 nghe v\u00e0 x\u00e1c nh\u1eadn transcript clip",
        exact: true,
      })
      .click();
    await expect(editor).toContainText("OWNER_APPROVED");
  }
  await details
    .getByRole("button", {
      name: "Snapshot ch\u1ec9 clip \u0111\u00e3 duy\u1ec7t",
      exact: true,
    })
    .click();
  const dataset = details.getByLabel("Reviewed dataset export");
  await expect(dataset.getByRole("button", { name: /^Export / })).toHaveCount(
    1,
  );
  await dataset.getByRole("button", { name: /^Export / }).click();
  await expect(
    dataset.getByRole("link", { name: "Portable ZIP", exact: true }),
  ).toBeVisible();
  const manifestResponse = await request.get(
    (await dataset
      .getByRole("link", { name: "Manifest JSON", exact: true })
      .getAttribute("href"))!,
  );
  const manifest = await manifestResponse.json();
  expect(manifest.clips).toHaveLength(2);
  expect(manifest.training_authorized).toBe(false);
  const zip = await request.get(
    (await dataset
      .getByRole("link", { name: "Portable ZIP", exact: true })
      .getAttribute("href"))!,
  );
  const hash = createHash("sha256")
    .update(await zip.body())
    .digest("hex");
  await expect(dataset).toContainText(hash);
  const before = await (
    await request.get("/api/v1/custom-voices/" + profile.id)
  ).json();
  await editors
    .first()
    .getByText("Adjust boundaries (new immutable clip)", { exact: true })
    .click();
  await editors.first().getByLabel("Recut start", { exact: true }).fill("0.15");
  await editors
    .first()
    .getByRole("button", { name: "Save adjusted clip", exact: true })
    .click();
  await expect(
    details.getByLabel("Transcript clip", { exact: true }),
  ).toHaveCount(2);
  await details.getByLabel("Show superseded clips", { exact: true }).check();
  await expect(
    details.getByLabel("Transcript clip", { exact: true }),
  ).toHaveCount(3);
  const after = await (
    await request.get("/api/v1/custom-voices/" + profile.id)
  ).json();
  expect(after.clips).toHaveLength(3);
  expect(before.datasets).toEqual(after.datasets);
  await page.reload();
  await page.getByRole("button", { name: "My Voices", exact: true }).click();
  await page
    .locator("article")
    .filter({ has: page.getByRole("heading", { name, exact: true }) })
    .getByRole("button", { name: "Voice Details", exact: true })
    .click();
  await expect(
    details.getByRole("link", { name: "Portable ZIP", exact: true }),
  ).toBeVisible();
  await expect(
    details.getByRole("region", {
      name: "Local speech recognition",
      exact: true,
    }),
  ).toHaveCount(1);
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: "test-results/corpus-manager-mobile.png",
    fullPage: true,
  });
});
