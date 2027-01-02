import { expect, test } from "@playwright/test";
test("demo dashboard and verified model reports are readable without creating real outcomes", async ({
  page,
}) => {
  await page.goto("/sign-in");
  await page.getByRole("button", { name: "Explore demo", exact: true }).click();
  await expect(page).toHaveURL(/\/campaigns\/[^/]+\/ranking$/);
  await page.getByRole("link", { name: "Dashboard", exact: true }).click();
  await expect(
    page.getByText("No final outcomes", { exact: true }),
  ).toBeVisible();
  await page
    .getByRole("link", { name: "Model analytics", exact: true })
    .click();
  await expect(
    page.getByRole("region", {
      name: "Global mean absolute SHAP",
      exact: true,
    }),
  ).toBeVisible();
  for (const title of [
    "Model card",
    "Data quality report",
    "Experiment comparison",
  ]) {
    await page.getByRole("button", { name: title, exact: true }).click();
    await expect(
      page.getByRole("article", { name: "Model document" }),
    ).toContainText("Synthetic");
  }
  await page.setViewportSize({ width: 360, height: 800 });
  await page.getByRole("button", { name: "Dark mode", exact: true }).click();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
  await page.screenshot({
    path: "../.local/runtime/p9-model-mobile-dark.png",
    fullPage: true,
  });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  await expect(
    page.getByRole("button", { name: "Model card", exact: true }),
  ).toBeVisible();
  const documents = page.getByRole("navigation", { name: "Model documents" });
  const toolbar = await documents.evaluate(({ clientWidth, scrollWidth }) => ({
    clientWidth,
    scrollWidth,
  }));
  expect(
    toolbar.scrollWidth,
    "Model document buttons fit their toolbar",
  ).toBeLessThanOrEqual(toolbar.clientWidth);
  const pageWidth = await page.evaluate(() => ({
    viewport: innerWidth,
    content: document.documentElement.scrollWidth,
  }));
  expect(
    pageWidth.content,
    "Model analytics fits the viewport",
  ).toBeLessThanOrEqual(pageWidth.viewport);
  await page.screenshot({
    path: "../.local/runtime/p10-model-zoom-200.png",
    fullPage: true,
  });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "";
  });
  await page.goto("/models/unavailable-version");
  await expect(page.getByRole("status")).toContainText(
    "No newer version was substituted",
  );
  await page.goto("/reports");
  await expect(page.getByRole("status")).toContainText(
    "require a registered account",
  );
  await expect(
    page.getByRole("button", { name: "Create pinned report", exact: true }),
  ).toHaveCount(0);
  const active = await (await page.request.get("/api/v1/auth/session")).json();
  expect(
    (
      await page.request.post("/api/v1/auth/signout", {
        headers: {
          Origin: "http://127.0.0.1:3100",
          "X-CSRF-Token": active.csrf_token,
        },
      })
    ).status(),
  ).toBe(204);
  const expired = await page.request.get("/api/v1/dashboard");
  expect(expired.status()).toBe(401);
  expect((await expired.json()).code).toBe("session_expired");
  await page.getByText("Menu", { exact: true }).click();
  await page.getByRole("link", { name: "Dashboard", exact: true }).click();
  await expect(page).toHaveURL(/\/sign-in$/);
  await page.goBack();
  await expect(page).toHaveURL(/\/sign-in$/);
  await expect(
    page.getByRole("heading", { name: "Analytics and reports", exact: true }),
  ).toHaveCount(0);
});
