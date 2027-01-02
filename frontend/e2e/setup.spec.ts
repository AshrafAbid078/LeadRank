import { expect, test } from "@playwright/test";

test("the home page reaches PostgreSQL through the same-origin API", async ({
  page,
  request,
}) => {
  await page.goto("/");

  const heading = page.getByRole("heading", {
    level: 1,
    name: "Who should we call first?",
  });
  await expect(heading).toBeVisible();
  await expect(page.getByRole("status")).toHaveText(
    "API and database connected.",
  );

  const response = await request.get("/api/v1/ready");
  expect(response.status()).toBe(200);
  expect(response.headers()["cache-control"]).toBe("no-store");
  expect(await response.json()).toEqual({
    status: "ready",
    database: "ok",
    schema: "0006_release",
    model: "synthetic-e2e-v1",
    release: "0.1.0-rc.1",
  });
  expect((await request.get("/api/v1/openapi.json")).status()).toBe(404);
  await page.setViewportSize({ width: 360, height: 800 });
  const widths = await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
    return {
      content: document.documentElement.scrollWidth,
      viewport: innerWidth,
    };
  });
  expect(widths.content).toBeLessThanOrEqual(widths.viewport);
});

test("the home page shows API and database failures and can retry", async ({
  page,
}) => {
  await page.route("**/api/v1/ready", (route) =>
    route.fulfill({
      status: 503,
      json: { status: "not_ready", database: "unavailable" },
    }),
  );
  await page.goto("/");
  await expect(page.getByRole("status")).toHaveText(
    "API is reachable. PostgreSQL is unavailable.",
  );

  await page.unroute("**/api/v1/ready");
  await page.route("**/api/v1/ready", (route) =>
    route.fulfill({
      status: 503,
      json: {
        status: "not_ready",
        database: "ok",
        schema: "incompatible",
        model: "unavailable",
      },
    }),
  );
  await page.getByRole("button", { name: "Check again" }).click();
  await expect(page.getByRole("status")).toHaveText(
    "API is reachable. The application is not ready. Try again after setup.",
  );
  await page.unroute("**/api/v1/ready");
  await page.route("**/api/v1/ready", (route) => route.abort());
  await page.getByRole("button", { name: "Check again" }).click();
  await expect(page.getByRole("status")).toHaveText(
    "Could not reach the LeadRank API.",
  );

  await page.unroute("**/api/v1/ready");
  await page.getByRole("button", { name: "Check again" }).click();
  await expect(page.getByRole("status")).toHaveText(
    "API and database connected.",
  );
});
