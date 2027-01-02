import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";

test("daily calling settles holds, corrects charges, imports outcomes and reconciles", async ({
  page,
}) => {
  test.setTimeout(90000);
  const email = "calling-" + Date.now() + "@example.com";
  const password = "long calling browser password";
  await page.goto("/sign-up");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page
    .getByRole("button", { name: "Create your account", exact: true })
    .click();
  await expect(page).toHaveURL(/\/account$/);
  await page.getByRole("link", { name: "Open campaigns" }).click();
  await page.getByRole("link", { name: "New campaign" }).click();
  await page
    .getByLabel("Campaign name", { exact: true })
    .fill("Calling workflow");
  await page.getByLabel("Total budget (BDT)", { exact: true }).fill("100.00");
  await page.getByLabel("Daily capacity", { exact: true }).fill("3");
  await page.getByLabel("Charge failed calls", { exact: true }).uncheck();
  await page
    .getByRole("button", { name: "Create campaign", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Calling workflow", exact: true }),
  ).toBeVisible();
  const base = new URL(page.url()).pathname;
  const sample = await page.request.get("/api/v1/samples/leads.csv");
  await page.getByRole("link", { name: "Upload CSV", exact: true }).click();
  await page.getByLabel("Customer CSV", { exact: true }).setInputFiles({
    name: "sample.csv",
    mimeType: "text/csv",
    buffer: await sample.body(),
  });
  await page.getByRole("button", { name: "Preview CSV", exact: true }).click();
  await page.getByLabel("I reviewed the counts and exclusions.").check();
  await page.getByRole("button", { name: "Accept eligible leads" }).click();
  await expect(page.getByText("Validated", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Continue to scoring" }).click();
  await page.getByRole("button", { name: "Score leads", exact: true }).click();
  await expect(page.getByText("Scored", { exact: true })).toBeVisible();
  await page
    .getByRole("button", { name: "Activate campaign", exact: true })
    .click();
  await expect(page.getByText("Active", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Daily calls", exact: true }).click();
  await page
    .getByRole("button", { name: "Generate today's list", exact: true })
    .click();
  const assignments = page.getByRole("region", {
    name: "Daily assignments",
    exact: true,
  });
  await expect(assignments.locator("tbody tr")).toHaveCount(3);
  await expect(
    page
      .getByRole("heading", { name: "Reserved", exact: true })
      .locator("..")
      .locator(".stat"),
  ).toContainText("60.00");
  const day = await page.getByLabel("List date", { exact: true }).inputValue();
  await page
    .getByRole("button", { name: "Generate today's list", exact: true })
    .click();
  await expect(assignments.locator("tbody tr")).toHaveCount(3);

  await page.getByRole("link", { name: "Overview", exact: true }).click();
  await page
    .getByRole("button", { name: "Pause campaign", exact: true })
    .click();
  await expect(page.getByText("Paused", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Daily calls", exact: true }).click();
  await expect(
    page.getByText("Calling is paused.", { exact: false }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Generate today's list", exact: true }),
  ).toHaveCount(0);

  async function save(index: number, code: string, correction = false) {
    const row = page
      .getByRole("region", { name: "Daily assignments", exact: true })
      .locator("tbody tr")
      .nth(index);
    await row
      .getByRole("button", {
        name: correction ? "Correct outcome" : "Record outcome",
        exact: true,
      })
      .click();
    const form = row.getByRole("form");
    await form.getByLabel("Outcome", { exact: true }).selectOption(code);
    await form
      .getByRole("button", { name: "Save outcome", exact: true })
      .click();
    await expect(row.getByRole("form")).toHaveCount(0);
  }
  await save(0, "subscribed");
  await save(1, "call_failed");
  await save(2, "not_contacted");
  const spent = page
    .getByRole("heading", { name: "Spent", exact: true })
    .locator("..")
    .locator(".stat");
  await expect(spent).toContainText("20.00");
  await save(1, "no_response", true);
  await expect(spent).toContainText("40.00");
  await save(1, "call_failed", true);
  await expect(spent).toContainText("20.00");
  await expect(
    page.getByText(
      "Reconciled: counters match ledger entries and pending holds.",
      { exact: true },
    ),
  ).toBeVisible();

  const desktop = page.viewportSize()!;
  await page.setViewportSize({ width: 360, height: 800 });
  const mobileFirst = assignments.locator("tbody tr").first();
  await mobileFirst
    .getByRole("button", { name: "Correct outcome", exact: true })
    .click();
  await expect(
    mobileFirst.getByLabel("Outcome", { exact: true }),
  ).toBeVisible();
  const tableFits = await assignments.evaluate(
    (region) => region.scrollWidth <= region.clientWidth,
  );
  expect(tableFits).toBe(true);
  await page.setViewportSize(desktop);

  const response = await page.request.get(
    "/api/v1" + base + "/daily-lists/" + day,
  );
  expect(response.ok()).toBeTruthy();
  const data = (await response.json()) as {
    items: { id: string; revision: number }[];
  };
  const csv =
    [
      "attempt_id,revision,outcome,occurred_on",
      [data.items[0].id, data.items[0].revision, "subscribed", day].join(","),
      [data.items[1].id, data.items[1].revision, "no_response", day].join(","),
      [data.items[2].id, 0, "subscribed", day].join(","),
    ].join("\n") + "\n";
  await page.getByLabel("Outcome CSV", { exact: true }).setInputFiles({
    name: "outcomes.csv",
    mimeType: "text/csv",
    buffer: Buffer.from(csv),
  });
  await page
    .getByRole("button", { name: "Import outcomes", exact: true })
    .click();
  const results = page.getByRole("region", {
    name: "Outcome import results",
    exact: true,
  });
  await expect(results.locator("tbody tr")).toHaveCount(3);
  await expect(
    results.locator("tbody tr").nth(0).locator("td").nth(1),
  ).toHaveText("unchanged");
  await expect(
    results.locator("tbody tr").nth(1).locator("td").nth(1),
  ).toHaveText("accepted");
  await expect(
    results.locator("tbody tr").nth(2).locator("td").nth(1),
  ).toHaveText("rejected");
  await expect(spent).toContainText("40.00");

  const downloadEvent = page.waitForEvent("download");
  await page
    .getByRole("link", { name: "Download daily CSV", exact: true })
    .click();
  const download = await downloadEvent;
  expect(download.suggestedFilename()).toBe("leadrank-daily-" + day + ".csv");
  const exported = await readFile((await download.path())!, "utf8");
  expect(exported.trim().split(/\r?\n/)).toHaveLength(4);
  expect(exported).toContain("attempt_sequence");
  expect(exported).toContain("no_response");

  await page.getByRole("link", { name: "Overview", exact: true }).click();
  await page
    .getByRole("button", { name: "Resume campaign", exact: true })
    .click();
  await expect(page.getByText("Active", { exact: true })).toBeVisible();
  page.once("dialog", (dialog) => dialog.accept());
  await page
    .getByRole("button", { name: "Complete campaign", exact: true })
    .click();
  await expect(page.getByText("Completed", { exact: true })).toBeVisible();
  await page
    .getByRole("button", { name: "Archive campaign", exact: true })
    .click();
  await expect(page.getByText("Archived", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Your account", exact: true }).click();
  await page.getByText("Delete account", { exact: true }).click();
  await page.getByLabel("Current password", { exact: true }).fill(password);
  await page
    .getByLabel("Type DELETE to confirm", { exact: true })
    .fill("DELETE");
  await page
    .getByRole("button", { name: "Delete my account permanently" })
    .click();
  await expect(page).toHaveURL(/\/sign-up$/);
});
