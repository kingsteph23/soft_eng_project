
import { test, expect } from '@playwright/test';

// Test 1: Successful login
test('User can log in successfully', async ({ page }) => {
  await page.goto('/login');

  await page.getByLabel('Email').fill('demo@mealprep.test');
  await page.getByLabel('Password', { exact: true })
    .fill('demo-password-2026');

  await page.getByRole('button', { name: 'Log in', exact: true })
    .click();

  await expect(page).toHaveURL('/');
  await expect(
    page.getByRole('button', { name: 'Log out' })
  ).toBeVisible();
});

// Test 2: Incorrect password
test('Invalid login credentials are rejected', async ({ page }) => {
  await page.goto('/login');

  await page.getByLabel('Email').fill('demo@mealprep.test');
  await page.getByLabel('Password', { exact: true })
    .fill('incorrect-password');

  await page.getByRole('button', { name: 'Log in', exact: true })
    .click();

  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page).toHaveURL('/login');
});

// Test 3: Successful logout
test('User can log out successfully', async ({ page }) => {
  await page.goto('/login');

  await page.getByLabel('Email').fill('demo@mealprep.test');
  await page.getByLabel('Password', { exact: true })
    .fill('demo-password-2026');

  await page.getByRole('button', { name: 'Log in', exact: true })
    .click();

  await page.getByRole('button', { name: 'Log out' }).click();

  await expect(page).toHaveURL('/login');

  // Verify that the session is no longer authenticated
  await page.goto('/meal-plan');
  await expect(page).toHaveURL('/login');
});

// Test 4: Protected page access
test('Unauthenticated user cannot access meal plan', async ({ page }) => {
  await page.goto('/meal-plan');

  await expect(page).toHaveURL('/login');
});
