import { test, expect } from '@playwright/test';

test.describe('Sticker Manager E2E', () => {
  test('loads main UI, opens import modal, navigates sections', async ({ page }) => {
    await page.goto('/');
    await expect(page.getByText('Sticker Manager')).toBeVisible();
    await expect(page.getByTestId('import-btn')).toBeVisible();

    // Open import modal
    await page.getByTestId('import-btn').click();
    await expect(page.getByText('Importar stickers')).toBeVisible();
    await page.keyboard.press('Escape');

    // Navigate to Packs
    await page.getByText('Gestionar').click();
    await expect(page.getByText('Paquetes de WhatsApp')).toBeVisible();

    // Navigate to Duplicates
    await page.getByText('Duplicados').click();
    await expect(page.getByText('Detección de duplicados y variantes')).toBeVisible();

    // Navigate to Settings
    await page.locator('button[title="Configuración"]').click();
    await expect(page.getByText('Configuración, IA y Copias de Seguridad')).toBeVisible();
  });
});
