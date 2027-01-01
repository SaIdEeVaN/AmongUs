import { test, expect } from '@playwright/test';

test.describe('AMONG US - CODE. CONFUSE. DETECT Event Control Frontend', () => {
  test('Entry page loads with zero console errors and sound toggle works', async ({ page }) => {
    const errors = [];
    // Ignore offline external font requests inside sandboxed/offline CI runs while still catching all app/runtime errors
    page.on('console', (msg) => {
      if (msg.type() === 'error' && !msg.text().includes('ERR_NAME_NOT_RESOLVED')) {
        errors.push(msg.text());
      }
    });
    page.on('pageerror', (err) => errors.push(err.message));

    await page.goto('/control');
    await expect(page).toHaveTitle('AMONG US - CODE. CONFUSE. DETECT');
    await expect(page.getByRole('heading', { name: /AMONG US/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Moderator Access/i })).toBeVisible();
    await expect(page.getByRole('link', { name: /Admin Access/i })).toBeVisible();

    const sfxBtn = page.getByRole('button', { name: /Enable sound effects|Mute sound effects/i }).first();
    await expect(sfxBtn).toBeVisible();
    await sfxBtn.click();
    await expect(sfxBtn).toHaveAttribute('aria-pressed', 'true');

    expect(errors).toEqual([]);
  });

  test('Global Projector strictly enforces role privacy and switches views', async ({ page }) => {
    await page.goto('/control/projector');
    await expect(page.getByTestId('projector-screen')).toBeVisible();
    await expect(page.getByTestId('projector-screen')).toHaveAttribute('data-privacy-mode', 'roles-masked');

    const bodyText = await page.textContent('body');
    expect(bodyText).not.toMatch(/\b(impostor|detective|engineer|crewmate)\b/i);

    await page.getByRole('button', { name: /Five Zones/i }).click();
    await expect(page.getByRole('heading', { name: 'Alpha Deck' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Epsilon Comms' })).toBeVisible();

    const zoneViewText = await page.textContent('body');
    expect(zoneViewText).not.toMatch(/\b(impostor|detective|engineer|crewmate)\b/i);
  });

  test('Moderator login scopes dashboard to assigned zone and operations work', async ({ page }) => {
    await page.goto('/control/moderator/login');
    await page.getByRole('button', { name: /Beta Bay/i }).click();
    await page.getByRole('button', { name: /Initialize Zone Console/i }).click();

    await expect(page).toHaveURL(/\/control\/moderator$/);
    await expect(page.getByRole('heading', { name: /Beta Bay Overview/i })).toBeVisible();

    // Clue approval
    await page.getByRole('link', { name: /Clue Approval/i }).click();
    await expect(page.getByRole('heading', { name: /Clue Approval/i })).toBeVisible();
    await page.getByRole('button', { name: /Approve Clue/i }).first().click();
    await expect(page.getByRole('button', { name: /^Approved$/i }).first()).toBeDisabled();

    // Back channel strictly read-only
    await page.getByRole('link', { name: /Back Channel/i }).click();
    await expect(page.getByText('Read-Only Access')).toBeVisible();
    await expect(page.locator('textarea, input[type="text"]')).toHaveCount(0);

    // Ejection confirmation dialog
    await page.getByRole('link', { name: /Ejection Confirmation/i }).click();
    await page.getByRole('button', { name: /Confirm Ejection/i }).click();
    await expect(page.getByRole('dialog')).toBeVisible();
    await page.getByRole('dialog').getByRole('button', { name: /Confirm Ejection/i }).click();
    await expect(page.getByRole('button', { name: /Ejection Locked In/i })).toBeDisabled();
  });

  test('Admin login, panic-freeze confirmation, score reason enforcement, and CSV exports', async ({ page }) => {
    await page.goto('/control/admin/login');
    await page.getByRole('button', { name: /Enter Admin Command Bridge/i }).click();
    await expect(page).toHaveURL(/\/control\/admin$/);
    await expect(page.getByRole('heading', { name: /Event Control Dashboard/i })).toBeVisible();

    // Round Control panic-freeze requires confirmation phrase
    await page.getByRole('link', { name: 'Round Control', exact: true }).click();
    await page.getByRole('button', { name: /Panic-Freeze/i }).click();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    const engageBtn = dialog.getByRole('button', { name: /Engage Freeze/i });
    await expect(engageBtn).toBeDisabled();
    await dialog.locator('input').fill('FREEZE');
    await expect(engageBtn).toBeEnabled();
    await engageBtn.click();
    await expect(page.getByText('PANIC FREEZE').first()).toBeVisible();

    // Scores requires mandatory reason
    await page.getByRole('link', { name: /Scores & Winners/i }).click();
    await page.getByRole('button', { name: /Apply Score Adjustment/i }).click();
    await expect(page.getByText(/mandatory reason is required/i)).toBeVisible();

    // Exports generate downloads
    await page.getByRole('link', { name: /^Exports$/i }).click();
    const downloadPromise = page.waitForEvent('download');
    await page.getByRole('button', { name: /Download Scores CSV/i }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toContain('among-us-scores');
  });

  test('Finale screens enforce reveal lock, replay author redaction, and judge verification gate', async ({ page }) => {
    // Reveal wall starts locked
    await page.goto('/control/finale/reveal');
    await expect(page.getByText('Reveal Locked')).toBeVisible();
    await page.getByRole('button', { name: /Authorize Reveal/i }).click();
    await expect(page.getByText('Finale Reveal Authorized')).toBeVisible();
    await page.getByRole('button', { name: /Reveal Next/i }).click();
    await expect(page.getByText('1 / 20 Revealed')).toBeVisible();

    // Sabotage replay starts redacted
    await page.goto('/control/finale/replay');
    await expect(page.getByText(/REDACTED/i).first()).toBeVisible();
    await page.getByRole('button', { name: /Authorize Author Replay/i }).click();
    await expect(page.getByText('Authors Disclosed')).toBeVisible();

    // Final results locked until verified
    await page.goto('/control/finale/results');
    await expect(page.getByText(/Awaiting Judges’ Verification/i)).toBeVisible();
    await page.getByRole('button', { name: /Simulate Judge Verification/i }).click();
    await expect(page.getByText(/Championship Podium/i)).toBeVisible();
  });

  test('Printables and countdown routes render cleanly', async ({ page }) => {
    await page.goto('/control/print/ballots');
    await expect(page.getByText(/Emergency Fallback Ballot/i)).toBeVisible();

    await page.goto('/control/print/scripts');
    await expect(page.getByRole('heading', { name: /Moderator Round Script/i })).toBeVisible();

    await page.goto('/control/print/certificates');
    await expect(page.getByText(/Certificate of Achievement/i)).toBeVisible();

    await page.goto('/control/countdown');
    await expect(page.getByText(/Lean-Stack Fallback Timer/i)).toBeVisible();
    await page.getByRole('button', { name: /^Start$/i }).click();
    await expect(page.getByRole('button', { name: /^Pause$/i })).toBeVisible();
  });
});
