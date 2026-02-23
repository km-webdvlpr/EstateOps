import { expect, test } from "@playwright/test";

test("unauthenticated user cannot access protected route", async ({ page }) => {
  await page.goto("/cases");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
});

test("non-admin user is blocked from admin page", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("estateops_token", "test-token");
    localStorage.setItem("estateops_role", "ANALYST");
  });

  await page.goto("/admin");
  await expect(page).toHaveURL(/\/forbidden$/);
  await expect(page.getByRole("heading", { name: "403 Forbidden" })).toBeVisible();
});

test("admin user can access admin page", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("estateops_token", "test-token");
    localStorage.setItem("estateops_role", "ADMIN");
  });

  await page.goto("/admin");
  await expect(page).toHaveURL(/\/admin$/);
  await expect(page.getByRole("heading", { name: "Admin Console" })).toBeVisible();
});

test("logout clears session and redirects to login", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("estateops_token", "test-token");
    localStorage.setItem("estateops_role", "ADMIN");
  });

  await page.goto("/");
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
});
