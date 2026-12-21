import { Page, expect } from '@playwright/test';

/**
 * Sign in through the real login form. The seeded accounts (admin@, planner@,
 * usman@, hira@, ali@, zara@fieldforce.test, password Demo@12345) come from
 * .env.example and the backend seed script.
 */
export async function signIn(page: Page, email: string, password = 'Demo@12345'): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  // Login redirects: Planner/Admin → /dashboard, FieldStaff → /field. Either
  // way we land off /login.
  await expect(page).not.toHaveURL(/\/login/);
}

/**
 * Sign the current user out so the next test starts cold. Hits the auth API
 * directly — more reliable than hunting for a "Sign out" button that may be
 * behind a role-dependent menu.
 */
export async function signOut(page: Page): Promise<void> {
  await page.request.post('/api/auth/logout').catch(() => undefined);
  await page.context().clearCookies();
}
