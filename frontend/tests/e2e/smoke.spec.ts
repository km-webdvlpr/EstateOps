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

test("critical flow: login to dashboard, open case detail, logout", async ({ page }) => {
  await page.route("**/api/auth/login", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        access_token: "mock-token",
        token_type: "bearer",
        role: "ANALYST",
        org: "DemoOrg",
      }),
    });
  });

  await page.route("**/api/cases?limit=200&offset=0", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        items: [
          {
            case_ref: "EST-TEST-0001",
            opened_date: "2026-02-01",
            province: "Gauteng",
            city: "Johannesburg",
            channel: "USSD",
            estate_value_band: "100k-250k",
            priority: "High",
            source_system: "Synthetic",
            current_stage_code: "DOCS_SUB",
            is_closed: false,
            risk_score: 75,
          },
        ],
        total: 1,
        limit: 200,
        offset: 0,
      }),
    });
  });

  await page.route("**/api/analytics/portfolio", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        backlog_by_stage: { DOCS_SUB: 1 },
        avg_stage_durations: [{ stage_code: "DOCS_SUB", avg_duration_days: 10 }],
        stuck_cases: [],
        doc_completeness: {
          total_docs: 10,
          received_docs: 8,
          verified_docs: 6,
          missing_docs: 2,
          completeness_ratio: 0.8,
        },
        masters_metrics: {
          cases_with_masters_touchpoint: 0,
          avg_masters_touchpoints: 0,
          high_friction_cases: 0,
        },
      }),
    });
  });

  await page.route("**/api/analytics/trends", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        items: [
          {
            week_start: "2026-02-17",
            avg_cycle_time: 50,
            avg_master_review_days: 5,
            new_cases_count: 1,
            closed_cases_count: 0,
          },
        ],
      }),
    });
  });

  await page.route("**/api/analytics/stuck-cases", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ items: [] }),
    });
  });

  await page.route("**/api/cases/EST-TEST-0001/documents", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([
        {
          stage_code: "DOCS_SUB",
          doc_type: "ID",
          is_received: true,
          verification_status: "Verified",
        },
      ]),
    });
  });

  await page.route("**/api/cases/EST-TEST-0001", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        case_ref: "EST-TEST-0001",
        opened_date: "2026-02-01",
        province: "Gauteng",
        city: "Johannesburg",
        channel: "USSD",
        estate_value_band: "100k-250k",
        marital_status: "Single",
        has_will: true,
        dispute_flag: false,
        low_liquidity_flag: false,
        informal_docs_flag: false,
        assigned_case_manager_user_key: "mgr",
        assigned_executor_user_key: "exec",
        priority: "High",
        source_system: "Synthetic",
      }),
    });
  });

  await page.route("**/api/cases/EST-TEST-0001/stages", async (route) => {
    await route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify([
        {
          stage_code: "DOCS_SUB",
          stage_name: "Docs Submitted",
          stage_start_date: "2026-02-01",
          stage_end_date: "2026-02-10",
          duration_days: 9,
          assigned_user_key: "mgr",
          master_office_involved: false,
        },
      ]),
    });
  });

  await page.goto("/login");
  await page.locator('label:has-text("Username")').locator("..").locator("input").fill("analyst");
  await page.fill('input[type="password"]', "Password123!");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/$/);

  await page.getByText("EST-TEST-0001").first().click();
  await expect(page).toHaveURL(/\/cases\/EST-TEST-0001$/);
  await expect(page.getByRole("heading", { name: /Case Detail:/ })).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/login$/);
});
