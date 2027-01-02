import { expect, test } from "@playwright/test";
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

test("signup, session rotation, logout, login and deletion work through the proxy", async ({
  page,
}) => {
  const email = "browser-" + Date.now() + "@example.com";
  const password = "long browser test password";
  await page.goto("/sign-up");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page
    .getByRole("button", { name: "Create your account", exact: true })
    .click();
  await expect(page).toHaveURL(/\/account$/);
  await expect(page.getByText(email, { exact: true })).toBeVisible();

  await page.goto("/");
  await page.getByRole("button", { name: "Explore demo", exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.getByRole("link", { name: "Your account", exact: true }).click();
  await expect(page.getByText(email, { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await expect(page).toHaveURL(/\/sign-in$/);
  await page.goto("/account");
  await expect(page).toHaveURL(/\/sign-in$/);
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/account$/);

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

test("demo is restricted and forgot password acknowledges any address", async ({
  page,
}) => {
  await page.goto("/sign-in");
  await page.getByRole("button", { name: "Explore demo" }).click();
  await expect(page).toHaveURL(/\/campaigns\/[^/]+\/ranking$/);
  await page.getByRole("link", { name: "Your account", exact: true }).click();
  await expect(page).toHaveURL(/\/account$/);
  await expect(page.getByText("Demo session.", { exact: false })).toBeVisible();
  await expect(page.getByText("Delete account", { exact: true })).toHaveCount(
    0,
  );
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.getByRole("link", { name: "Forgot password?" }).click();
  await page.getByLabel("Email", { exact: true }).fill("absent@example.com");
  await page.getByRole("button", { name: "Reset your password" }).click();
  await expect(page.getByRole("status")).toHaveText(
    "If this email can receive a reset link, it will arrive shortly.",
  );
});

test("a local reset message opens the form and changes the password", async ({
  page,
}) => {
  const email = "reset-" + Date.now() + "@example.com";
  const password = "original browser password";
  const updated = "updated browser password";
  await page.goto("/sign-up");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page
    .getByRole("button", { name: "Create your account", exact: true })
    .click();
  await expect(page).toHaveURL(/\/account$/);
  await page.goto("/forgot-password");
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByRole("button", { name: "Reset your password" }).click();
  await expect(page.getByRole("status")).toContainText("If this email");
  const directory = path.resolve("../.local/e2e-mail");
  let resetUrl = "";
  await expect
    .poll(async () => {
      try {
        const messages = await Promise.all(
          (await readdir(directory))
            .filter((name) => name.endsWith(".json"))
            .map(
              async (name) =>
                JSON.parse(
                  await readFile(path.join(directory, name), "utf8"),
                ) as {
                  to: string;
                  reset_url: string;
                },
            ),
        );
        resetUrl = messages.find((item) => item.to === email)?.reset_url || "";
        return Boolean(resetUrl);
      } catch {
        return false;
      }
    })
    .toBe(true);
  await page.goto(resetUrl);
  await expect(page).toHaveURL(/\/reset-password$/);
  await page.getByLabel("New password", { exact: true }).fill(updated);
  await page.getByRole("button", { name: "Set a new password" }).click();
  await expect(page.getByRole("status")).toContainText("Password updated");
  await page.getByRole("link", { name: "Sign in", exact: true }).click();
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByLabel("Password", { exact: true }).fill(updated);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(page).toHaveURL(/\/account$/);
  await page.getByText("Delete account", { exact: true }).click();
  await page.getByLabel("Current password", { exact: true }).fill(updated);
  await page
    .getByLabel("Type DELETE to confirm", { exact: true })
    .fill("DELETE");
  await page
    .getByRole("button", { name: "Delete my account permanently" })
    .click();
  await expect(page).toHaveURL(/\/sign-up$/);
});

test("sign-in remains usable on a narrow screen with keyboard navigation", async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 780 });
  await page.goto("/sign-in");
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("link", { name: "LeadRank", exact: true }),
  ).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Email", { exact: true })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByLabel("Password", { exact: true })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("button", { name: "Sign in", exact: true }),
  ).toBeFocused();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
});
