import { expect, type APIResponse, type Page } from "@playwright/test";
import { readFile } from "node:fs/promises";
type Command = (
  path: string,
  data: unknown,
  method?: string,
  revision?: number,
) => Promise<APIResponse>;
export async function verifyAnalytics(
  page: Page,
  base: string,
  command: Command,
) {
  let campaign = await (await page.request.get("/api/v1" + base)).json();
  expect(
    (
      await command(
        base + "/transitions",
        { target: "Active" },
        "POST",
        campaign.revision,
      )
    ).status(),
  ).toBe(200);
  expect((await command(base + "/daily-lists", {})).status()).toBe(201);
  campaign = await (await page.request.get("/api/v1" + base)).json();
  const day = campaign.local_date;
  const daily = await (
    await page.request.get("/api/v1" + base + "/daily-lists/" + day)
  ).json();
  expect(daily.items).toHaveLength(2);
  for (const [index, outcome] of ["subscribed", "not_subscribed"].entries()) {
    const item = daily.items[index];
    expect(
      (
        await command(
          base + "/attempts/" + item.id + "/outcome",
          { outcome, occurred_on: day, revision: item.revision },
          "PUT",
        )
      ).status(),
    ).toBe(200);
  }
  await page.goto("/dashboard");
  await expect(
    page.getByRole("heading", { name: "Dashboard", exact: true }),
  ).toBeVisible();
  await expect(
    page
      .getByRole("heading", { name: "Observed conversion", exact: true })
      .locator("..")
      .locator(".stat"),
  ).toHaveText("50.00%");
  await expect(page.getByText("100.00%", { exact: true })).toBeVisible();
  await page.goto(base + "/monitoring");
  await expect(
    page.getByRole("heading", { name: "Live campaign analytics", exact: true }),
  ).toBeVisible();
  await page.getByText(/^job · TV/).click();
  await expect(
    page.getByRole("region", { name: "job distribution", exact: true }),
  ).toBeVisible();
  const created = page.waitForResponse(
    (response) =>
      response.url().endsWith(base + "/reports") &&
      response.request().method() === "POST",
  );
  await page
    .getByRole("button", { name: "Create pinned report", exact: true })
    .click();
  const response = await created;
  expect(response.status()).toBe(201);
  const report = await response.json();
  await expect(
    page.getByRole("heading", { name: "Pinned report snapshot", exact: true }),
  ).toBeVisible();
  expect(report.rates.coverage).toBe(1);
  expect(report.rates.observed_conversion).toBe(0.5);
  const csvDownload = page.waitForEvent("download");
  await page
    .getByRole("link", { name: "Download report CSV", exact: true })
    .click();
  const csv = await csvDownload;
  const csvBytes = await readFile((await csv.path())!);
  expect(csvBytes.toString()).toContain("rates.observed_conversion,0.5");
  expect(csvBytes.toString()).toContain("report_id," + report.report_id);
  const pdfDownload = page.waitForEvent("download");
  await page
    .getByRole("link", { name: "Download report PDF", exact: true })
    .click();
  const pdf = await pdfDownload;
  const pdfBytes = await readFile((await pdf.path())!);
  expect(pdf.suggestedFilename()).toBe("leadrank-report.pdf");
  expect(pdfBytes.subarray(0, 8).toString()).toBe("%PDF-1.4");
  expect(pdfBytes.toString("ascii")).toContain(
    "rates.observed_conversion = 0.5",
  );
  await page.screenshot({
    path: "../.local/runtime/p9-report-desktop.png",
    fullPage: true,
  });
  const first = daily.items[0];
  expect(
    (
      await command(
        base + "/attempts/" + first.id + "/outcome",
        { outcome: "not_subscribed", occurred_on: day, revision: 1 },
        "PUT",
      )
    ).status(),
  ).toBe(200);
  await page
    .getByRole("button", { name: "Refresh live analytics", exact: true })
    .click();
  await expect(
    page
      .getByRole("heading", { name: "Observed conversion", exact: true })
      .locator("..")
      .locator(".stat"),
  ).toHaveText("0.00%");
  await page.getByRole("button", { name: /Open report / }).click();
  await expect(
    page
      .getByRole("heading", { name: "Observed conversion", exact: true })
      .locator("..")
      .locator(".stat"),
  ).toHaveText("50.00%");
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Pinned report snapshot", exact: true }),
  ).toBeVisible();
  await expect(
    page
      .getByRole("heading", { name: "Observed conversion", exact: true })
      .locator("..")
      .locator(".stat"),
  ).toHaveText("50.00%");
  await page.setViewportSize({ width: 360, height: 800 });
  await page.getByRole("button", { name: "Dark mode", exact: true }).click();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "../.local/runtime/p9-report-mobile-dark.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 1280, height: 900 });
  campaign = await (await page.request.get("/api/v1" + base)).json();
  if (campaign.state === "Active" || campaign.state === "Paused")
    expect(
      (
        await command(
          base + "/transitions",
          { target: "Completed" },
          "POST",
          campaign.revision,
        )
      ).status(),
    ).toBe(200);
  else expect(campaign.state).toBe("Completed");
  await page.goto("/simulator?campaign_id=" + campaign.id);
  await expect(
    page.getByRole("button", { name: "Load Saved reach plan", exact: true }),
  ).toBeVisible();
}
