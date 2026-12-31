import { expect, test } from "@playwright/test";

test("the home page reaches PostgreSQL through the same-origin API", async ({
  page,
  request,
}) => {
  await page.goto("/");

  const heading = page.getByRole("heading", { level: 1, name: "LeadRank" });
  await expect(heading).toBeVisible();
  await expect(heading).toHaveCSS("font-size", "36px");
  await expect(page.getByRole("status")).toHaveText(
    "API and database connected.",
  );

  const response = await request.get("/api/v1/ready");
  expect(response.status()).toBe(200);
  expect(response.headers()["cache-control"]).toBe("no-store");
  expect(await response.json()).toEqual({ status: "ready", database: "ok" });
  expect((await request.get("/api/v1/openapi.json")).status()).toBe(404);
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
