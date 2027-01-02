import { expect, test } from "@playwright/test";
import { readFile } from "node:fs/promises";

test("a manager creates, validates, scores and downloads a campaign ranking", async ({
  page,
}) => {
  test.setTimeout(60000); // Full workflow includes session/retention checks under concurrent CI load.
  const email = "campaign-" + Date.now() + "@example.com";
  const password = "long campaign test password";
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
    .fill("Browser test campaign");
  await page.getByLabel("Total budget (BDT)", { exact: true }).fill("1000.29");
  await page.getByLabel("Charge failed calls", { exact: true }).uncheck();
  let firstCreatedId = "";
  const keys: string[] = [];
  await page.route("**/api/v1/campaigns", async (route) => {
    if (route.request().method() !== "POST") {
      await route.continue();
      return;
    }
    keys.push(route.request().headers()["idempotency-key"]);
    if (!firstCreatedId) {
      const committed = await route.fetch();
      expect(committed.status()).toBe(201);
      firstCreatedId = (await committed.json()).id;
      await route.abort("failed");
    } else {
      await route.continue();
    }
  });
  await page
    .getByRole("button", { name: "Create campaign", exact: true })
    .click();
  await expect(page.getByRole("status")).toContainText("Failed to fetch");
  await page
    .getByRole("button", { name: "Create campaign", exact: true })
    .click();
  await expect(page).toHaveURL(
    new RegExp("/campaigns/" + firstCreatedId + "$"),
  );
  expect(keys).toHaveLength(2);
  expect(keys[0]).toBe(keys[1]);
  await expect(
    page.getByRole("heading", { name: "Browser test campaign", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Draft", { exact: true })).toBeVisible();
  const campaignUrl = page.url();
  await page.getByRole("link", { name: "Settings", exact: true }).click();
  await expect(
    page.getByLabel("Total budget (BDT)", { exact: true }),
  ).toHaveValue("1000.29");
  await expect(
    page.getByLabel("Charge failed calls", { exact: true }),
  ).not.toBeChecked();
  await page.getByRole("link", { name: "Overview", exact: true }).click();
  const response = await page.request.get("/api/v1/samples/leads.csv");
  expect(response.ok()).toBeTruthy();
  const sample = await response.body();
  expect(response.headers()["x-leadrank-model-version"]).toBe(
    "synthetic-e2e-v1",
  );
  await page.getByRole("link", { name: "Upload CSV", exact: true }).click();
  await page.getByLabel("Customer CSV", { exact: true }).setInputFiles({
    name: "sample.csv",
    mimeType: "text/csv",
    buffer: sample,
  });
  await page.getByRole("button", { name: "Preview CSV", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Import preview" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Accept eligible leads" }),
  ).toBeDisabled();
  await page.getByLabel("I reviewed the counts and exclusions.").check();
  await page.getByRole("button", { name: "Accept eligible leads" }).click();
  await expect(page.getByText("Validated", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Continue to scoring" }).click();
  await page.getByRole("button", { name: "Score leads", exact: true }).click();
  await expect(page.getByText("Scored", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Ranking", exact: true }).click();
  const table = page.getByRole("region", { name: "Lead ranking", exact: true });
  await expect(table.locator("tbody tr")).toHaveCount(20);
  const downloadEvent = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download ranked CSV" }).click();
  const download = await downloadEvent;
  expect(download.suggestedFilename()).toBe("leadrank-ranking.csv");
  const csv = await readFile((await download.path())!, "utf8");
  expect(csv.trim().split(/\r?\n/)).toHaveLength(21);
  expect(csv).toContain("synthetic-e2e-v1");
  await page
    .getByLabel("Exact customer ID", { exact: true })
    .fill("SAMPLE_0001");
  await page.getByRole("button", { name: "Search ranking" }).click();
  await expect(table.locator("tbody tr")).toHaveCount(1);
  await page.goto(campaignUrl);
  await page
    .getByRole("button", { name: "Duplicate settings", exact: true })
    .click();
  await expect(
    page.getByRole("heading", {
      name: "Browser test campaign (copy)",
      exact: true,
    }),
  ).toBeVisible();
  await expect(page.getByText("Draft", { exact: true })).toBeVisible();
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

test("demo shows synthetic rankings on narrow screens and both themes", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 780 });
  await page.goto("/");
  await page.getByRole("button", { name: "Explore demo", exact: true }).click();
  await expect(page).toHaveURL(/\/campaigns\/[^/]+\/ranking$/);
  await page.getByRole("link", { name: "All campaigns", exact: true }).click();
  await expect(
    page.getByText("Demo workspace.", { exact: false }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: "New campaign" })).toHaveCount(0);
  await page
    .getByRole("link", { name: "Sample campaign", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Sample campaign", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Duplicate settings" }),
  ).toHaveCount(0);
  await page.getByRole("link", { name: "Ranking", exact: true }).click();
  await expect(
    page
      .getByRole("region", { name: "Lead ranking", exact: true })
      .locator("tbody tr"),
  ).toHaveCount(20);
  await page.getByRole("button", { name: "Dark mode", exact: true }).click();
  await expect(page.locator(".workspace")).toHaveAttribute(
    "data-theme",
    "dark",
  );
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await expect(
    page.getByRole("button", { name: "Light mode", exact: true }),
  ).toBeVisible();
  const menu = page.getByText("Menu", { exact: true });
  await menu.click();
  await expect(
    page.getByRole("link", { name: "Dashboard", exact: true }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Dashboard", exact: true }).focus();
  await page.keyboard.press("Escape");
  await expect(menu).toBeFocused();
  await expect(
    page.getByRole("link", { name: "Dashboard", exact: true }),
  ).toBeHidden();

  await page.getByLabel("Exact customer ID").fill("SAMPLE_0002");
  await page
    .getByRole("button", { name: "Search ranking", exact: true })
    .click();
  const ranking = page.getByRole("region", { name: "Lead ranking" });
  await expect(ranking.locator("tbody tr")).toHaveCount(1);
  await ranking.getByRole("link", { name: "SAMPLE_0002", exact: true }).click();
  await page
    .getByRole("link", { name: "Back to ranking", exact: true })
    .click();
  await expect(page.getByLabel("Exact customer ID")).toHaveValue("SAMPLE_0002");
  await expect(
    ranking.getByRole("link", { name: "SAMPLE_0002", exact: true }),
  ).toBeFocused();
});
