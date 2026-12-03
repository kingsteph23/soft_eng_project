
import { test, expect } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  await page.goto('/login');

  await page.getByLabel('Email').fill('demo@mealprep.test');
  await page.getByLabel('Password', { exact: true })
    .fill('demo-password-2026');

  await page.getByRole('button', { name: 'Log in', exact: true })
    .click();

  await expect(page).toHaveURL('/');

  await page.getByRole('navigation')
    .getByRole('link', { name: 'Foods & Recipes' })
    .click();
});

// Test 1: Search for an existing food
test('Search for chicken in the food database', async ({ page }) => {
  await page.getByLabel('Search foods').fill('chicken');

  await expect(
    page.getByText(/\d+ foods found/)
  ).toBeVisible();
});

// Test 2: Search for a nonexistent food
test('Search for nonexistent food', async ({ page }) => {
  const searchCompleted = page.waitForResponse(
    response =>
      response.url().includes('/api/foods/') &&
      response.url().includes('zzzznonexistentfood') &&
      response.ok()
  );

  await page.getByLabel('Search foods')
    .fill('zzzznonexistentfood');

  await searchCompleted;

  await expect(
    page.getByText('No foods found.', { exact: true })
  ).toBeVisible();
});

// Test 3: Save a custom food and verify persistence
test('Create and save a custom food', async ({ page }) => {
  const foodName = `E2E Protein Shake ${Date.now()}`;

  await page.getByRole('tab', { name: 'My foods' }).click();

  await page.getByLabel('Name', { exact: true }).fill(foodName);
  await page.getByLabel('Calories (kcal)').fill('200');
  await page.getByLabel('Protein (g)').fill('25');
  await page.getByLabel('Carbs (g)').fill('15');
  await page.getByLabel('Fat (g)').fill('5');

  await page.getByRole('button', { name: 'Save food' }).click();

  await expect(
    page.getByText(`Saved "${foodName}".`, { exact: false })
  ).toBeVisible();

  // Reload the page to verify database persistence
  await page.reload();
  await page.getByRole('tab', { name: 'My foods' }).click();

  await expect(
    page.getByText(foodName, { exact: true })
  ).toBeVisible();

  // Remove the test food
  const foodRow = page.getByRole('listitem').filter({
    hasText: foodName,
  });

  page.once('dialog', dialog => dialog.accept());
  await foodRow.getByRole('button', { name: 'Remove' }).click();

  await expect(foodRow).toHaveCount(0);
});
