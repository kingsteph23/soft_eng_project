
import { test, expect } from '@playwright/test';

// Log in before each test
test.beforeEach(async ({ page }) => {
  await page.goto('/login');

  await page.getByLabel('Email').fill('demo@mealprep.test');
  await page.getByLabel('Password', { exact: true })
    .fill('demo-password-2026');

  await page.getByRole('button', { name: 'Log in', exact: true })
    .click();

  await expect(page).toHaveURL('/');
});

const pages = [
  { name: 'Meal Plan', url: '/meal-plan' },
  { name: 'Foods & Recipes', url: '/foods' },
  { name: 'Goals', url: '/goals' },
  { name: 'Calendar', url: '/calendar' },
  { name: 'Settings', url: '/settings' },
];

for (const destination of pages) {
  test(`Navigate to ${destination.name}`, async ({ page }) => {
    await page.getByRole('navigation')
      .getByRole('link', {
        name: destination.name,
        exact: true,
      })
      .click();

    await expect(page).toHaveURL(destination.url);
    await expect(page.getByRole('main')).toBeVisible();
  });
}
