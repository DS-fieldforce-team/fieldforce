import { expect, test } from '@playwright/test';
import { signIn, signOut } from './helpers';

/**
 * Field leg of the happy path: a field staff logs in and lands on today's
 * jobs. Completing a job needs the photo + signature flow and a geolocation
 * permission grant, which the frontend readme lists as a demo-only step; the
 * smoke here proves the stack reaches the field app and loads the day.
 */
test.describe('Field staff opens their day', () => {
  test.beforeEach(async ({ page }) => {
    await signOut(page);
  });

  test('signs in and sees today', async ({ page, context, baseURL }) => {
    // Grant geolocation up front — the field app refuses to go on duty
    // without it, and the location banner complains loudly otherwise.
    const origin = baseURL ? new URL(baseURL).origin : undefined;
    await context.grantPermissions(['geolocation'], origin ? { origin } : undefined);
    await context.setGeolocation({ latitude: 31.5204, longitude: 74.3587 }); // Lahore

    await signIn(page, 'usman@fieldforce.test');

    // Field staff land on /field.
    await expect(page).toHaveURL(/\/field/);
    await expect(page.getByRole('heading', { name: 'My day' })).toBeVisible();

    // The duty toggle or the empty-state copy proves the day loaded.
    const dutyToggle = page.getByRole('button', { name: /Go on duty|Go off duty/ });
    const emptyMessage = page.getByText(/No jobs scheduled for today/);
    await expect(dutyToggle.or(emptyMessage)).toBeVisible();
  });
});
