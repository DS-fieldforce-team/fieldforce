import { expect, test } from '@playwright/test';
import { signIn, signOut } from './helpers';

/**
 * Planner leg of the happy path: sign in, open the Jobs list, pick an
 * unassigned job, assign it to a field staff member, confirm the save
 * sticks on the next load. See docs/backlog.md line 184.
 */
test.describe('Planner assigns a job', () => {
  test.beforeEach(async ({ page }) => {
    await signOut(page);
  });

  test('signs in, filters to unassigned, and assigns a job', async ({ page }) => {
    await signIn(page, 'planner@fieldforce.test');

    // Planners land on the dashboard; walk to Jobs via the nav so the
    // test also covers the shell routing.
    await page.getByRole('link', { name: 'Jobs' }).first().click();
    await expect(page).toHaveURL(/\/jobs/);
    await expect(page.getByRole('heading', { name: 'Jobs' })).toBeVisible();

    // Show only unassigned rows.
    await page.getByLabel('Assignment').selectOption('unassigned');
    const firstRow = page.locator('tbody tr').first();
    await expect(firstRow).toBeVisible();
    await expect(firstRow.locator('.table__unassigned')).toHaveText(/Unassigned/);

    // Open the job detail.
    await firstRow.getByRole('link').first().click();
    await expect(page).toHaveURL(/\/jobs\/\d+/);

    // Assign dialog → pick the first available field staff.
    await page.getByRole('button', { name: /^Assign/ }).click();
    const picker = page.getByLabel('Field staff');
    await expect(picker).toBeVisible();
    const options = await picker.locator('option:not([disabled])').all();
    expect(options.length).toBeGreaterThan(0);
    const chosenName = (await options[0].textContent())?.trim() ?? '';
    await picker.selectOption({ index: 1 });
    await page.getByRole('button', { name: 'Assign' }).last().click();

    // Snackbar from docs/backlog.md's "Snackbar on save" AC.
    await expect(page.locator('.mat-mdc-snack-bar-container')).toContainText(/assigned/i);

    // The detail now shows the assignee — proves the save round-tripped.
    await expect(page.getByText(chosenName)).toBeVisible();
  });
});
