import { expect, test } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { verifyAnalytics } from "./analytics-workflow";

test("lead explanation and two plans save, reload after source removal, and delete", async ({
  page,
}) => {
  test.setTimeout(90000);
  const email = "scenario-" + Date.now() + "@example.com",
    password = "long scenario browser password";
  await page.goto("/sign-up");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page
    .getByRole("button", { name: "Create your account", exact: true })
    .click();
  await expect(page).toHaveURL(/\/account$/);
  async function command(
    path: string,
    data: unknown,
    method = "POST",
    revision?: number,
  ) {
    const user = await (await page.request.get("/api/v1/auth/session")).json();
    return page.request.fetch("/api/v1" + path, {
      method,
      headers: {
        Origin: "http://127.0.0.1:3100",
        "X-CSRF-Token": user.csrf_token,
        "Idempotency-Key": randomUUID(),
        ...(revision === undefined ? {} : { "If-Match": String(revision) }),
      },
      data,
    });
  }
  try {
    const created = await command("/campaigns", {
      name: "Scenario workflow",
      budget_minor: 10000,
      cost_per_call_minor: 2000,
      daily_capacity: 2,
      start_date: new Date().toISOString().slice(0, 10),
      duration_days: 2,
      value_per_subscription_minor: 15000,
    });
    expect(created.status()).toBe(201);
    let row = await created.json();
    const base = "/campaigns/" + row.id;
    const sample = await page.request.get("/api/v1/samples/leads.csv");
    const user = await (await page.request.get("/api/v1/auth/session")).json();
    const preview = await page.request.post("/api/v1" + base + "/imports", {
      headers: {
        Origin: "http://127.0.0.1:3100",
        "X-CSRF-Token": user.csrf_token,
        "If-Match": String(row.revision),
      },
      multipart: {
        file: {
          name: "synthetic.csv",
          mimeType: "text/csv",
          buffer: await sample.body(),
        },
      },
    });
    expect(preview.status()).toBe(200);
    row = await preview.json();
    const accepted = await command(
      base + "/imports/" + row.import_preview.id + "/accept",
      { counts: row.import_preview.counts },
      "POST",
      row.revision,
    );
    expect(accepted.status()).toBe(200);
    row = await accepted.json();
    const scored = await command(base + "/score", {}, "POST", row.revision);
    expect(scored.status()).toBe(200);
    row = await scored.json();
    await page.goto(base + "/ranking");
    await page
      .getByRole("button", { name: "Search ranking", exact: true })
      .click();
    const topLead = page.getByRole("link", { name: /SAMPLE_/ }).first();
    const topId = await topLead.textContent();
    await topLead.click();
    await expect(
      page.getByRole("heading", { name: topId ?? "", exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole("region", { name: "Feature influences" }),
    ).toContainText("Previous");
    await page
      .getByText("How SHAP works and exact inputs", { exact: true })
      .click();
    await expect(
      page.getByText("Class: Subscribed", { exact: false }),
    ).toBeVisible();
    await page.getByRole("link", { name: "Back to ranking" }).click();
    await page
      .getByRole("link", { name: "Open simulator", exact: true })
      .click();
    await expect(
      page.getByRole("heading", { name: "Scenario simulator", exact: true }),
    ).toBeVisible();
    const a = page.getByRole("group", { name: "Scenario A", exact: true }),
      b = page.getByRole("group", { name: "Scenario B", exact: true });
    await expect(a.getByLabel("Budget (BDT)", { exact: true })).toHaveValue(
      "100.00",
    );
    await b.getByLabel("Daily capacity", { exact: true }).fill("1");
    await expect(
      page.getByRole("combobox", { name: "Source campaign" }),
    ).toHaveValue(row.id);
    expect(
      await page
        .locator("form")
        .first()
        .evaluate((form: HTMLFormElement) => form.checkValidity()),
    ).toBeTruthy();
    await page
      .getByRole("button", { name: "Compare scenarios", exact: true })
      .click();
    const comparison = page.getByRole("region", {
      name: "Scenario comparison",
    });
    await expect(comparison).toBeVisible();
    await expect(
      comparison.getByRole("row", { name: /Expected subscriptions/ }),
    ).toContainText("2.0000");
    await page
      .getByLabel("Scenario A name", { exact: true })
      .fill("Saved reach plan");
    const saveKeys: string[] = [];
    await page.route("**/api/v1" + base + "/scenarios", async (route) => {
      saveKeys.push(route.request().headers()["idempotency-key"]);
      if (saveKeys.length === 1) {
        const committed = await route.fetch();
        expect(committed.status()).toBe(201);
        await route.abort("failed");
      } else await route.continue();
    });
    await page
      .getByRole("button", { name: "Save scenario A", exact: true })
      .click();
    await expect(page.getByRole("status")).toContainText(
      "Refresh saved scenarios before retrying",
    );
    await page
      .getByRole("button", { name: "Save scenario A", exact: true })
      .click();
    await page
      .getByRole("button", { name: "Load Saved reach plan", exact: true })
      .click();
    expect(saveKeys).toHaveLength(2);
    expect(saveKeys[0]).toBe(saveKeys[1]);
    await expect(
      page.getByRole("button", { name: "Load Saved reach plan", exact: true }),
    ).toHaveCount(1);
    await expect(
      page.getByRole("region", { name: "Saved snapshot" }),
    ).toContainText("Saved reach plan");
    let current = await (await page.request.get("/api/v1" + base)).json();
    expect(current.revision).toBe(row.revision);
    await verifyAnalytics(page, base, command);
    current = await (await page.request.get("/api/v1" + base)).json();
    expect(
      (
        await command(
          base,
          { confirmation: "DELETE" },
          "DELETE",
          current.revision,
        )
      ).status(),
    ).toBe(204);
    await page.reload();
    await page
      .getByRole("button", { name: "Load Saved reach plan", exact: true })
      .click();
    await expect(
      page.getByRole("region", { name: "Saved snapshot" }),
    ).toContainText("Source campaign removed");
    await page.setViewportSize({ width: 360, height: 800 });
    await expect(
      page.getByRole("button", { name: "Light mode", exact: true }),
    ).toBeVisible();
    await expect(
      page.getByRole("region", { name: "Saved snapshot" }),
    ).toBeVisible();
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBeTruthy();
    await page.screenshot({
      path: "../.local/runtime/p8-simulator-mobile-dark.png",
      fullPage: true,
    });
    await page
      .getByLabel("Permanently delete this saved scenario", { exact: true })
      .check();
    await page
      .getByRole("button", { name: "Delete saved scenario", exact: true })
      .click();
    await expect(page.getByRole("status")).toContainText("Scenario deleted");
  } finally {
    const deleted = await command(
      "/account",
      { password, confirmation: "DELETE" },
      "DELETE",
    );
    expect(deleted.status()).toBe(204);
  }
});

test("demo can compare synthetic plans but cannot save", async ({ page }) => {
  await page.goto("/sign-in");
  await page.getByRole("button", { name: /demo/i }).click();
  await expect(page).toHaveURL(/\/campaigns\/[^/]+\/ranking$/);
  await page.goto("/simulator");
  await page
    .getByRole("button", { name: "Compare scenarios", exact: true })
    .click();
  await expect(
    page.getByRole("region", { name: "Scenario comparison" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", {
      name: "Both plans reach up to 4",
      exact: true,
    }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Try three calls a day", exact: true })
    .click();
  await expect(
    page.getByRole("region", { name: "Scenario comparison" }),
  ).toHaveCount(0);
  await page
    .getByRole("button", { name: "Compare scenarios", exact: true })
    .click();
  await expect(
    page.getByRole("heading", {
      name: "Plan A reaches up to 5 · Plan B up to 6",
      exact: true,
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Save scenario A", exact: true }),
  ).toHaveCount(0);
  await expect(
    page.getByText("Synthetic demo: unsaved comparisons only.", {
      exact: true,
    }),
  ).toHaveCount(0);
  // The result replaces the initial notice; save controls remain absent.
});
