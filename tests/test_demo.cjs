const assert = require('node:assert/strict');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const fs = require('node:fs/promises');
const { chromium } = require('playwright');

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_EXECUTABLE || undefined, headless: true,
  });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on('pageerror', err => errors.push(err.message));
    const root = path.resolve(__dirname, '..');
    const docs = await fs.readFile(path.join(root, 'docs/index.html'), 'utf8');
    assert.equal(await fs.readFile(path.join(root, 'index.html'), 'utf8'), docs);
    assert.equal(await fs.readFile(path.join(root, 'app/static/index.html'), 'utf8'), docs);

    await page.goto(pathToFileURL(path.join(root, 'docs/index.html')).href);
    const click = selector => page.locator(selector).click();
    const value = selector => page.locator(selector).textContent();
    const verdict = async expected => assert.equal(await value('#verdictTitle'), 'Decisão do Gate: ' + expected);

    await verdict('NO-GO');
    assert.equal(await value('#outPpk'), '0,88');
    await click('#btnLoadGo');
    await verdict('GO');
    assert.equal(await value('#outPpk'), '1,56');
    await click('[data-tab=ppk]');
    await click('#modeRaw');
    for (const sample of ['', '12,05', '12.00; 12.00', '11.99; inválido; 12.01', '12,01,12,03']) {
      await page.locator('#rawValues').fill(sample);
      await verdict('NO-GO');
      assert.equal(await value('#outPpk'), '—');
      assert.equal(await page.locator('#btnExportJson').isDisabled(), true);
      assert.doesNotMatch(await value('#reportPreview'), /Ppk[^\n]*1,56/);
    }
    for (const sample of ['11,99; 12,01', '11.99, 12.01', '11.99,12.01']) {
      await page.locator('#rawValues').fill(sample);
      await verdict('GO');
      assert.equal(await value('#outPpk'), '3,54');
      assert.equal(await page.locator('#btnExportJson').isEnabled(), true);
    }
    await click('#btnLoadSample30');
    assert.match(await value('#rawMeta'), /n = 30/);
    await click('#modeSummary');
    assert.equal(await value('#outPpk'), '1,56');
    await verdict('GO');

    await click('[data-tab=matriz]');
    await page.locator('.block-head').filter({ hasText: 'Travas de chão de fábrica' }).click();
    const row = code => page.locator('.item-row').filter({ hasText: code + ' ·' });
    await row('D2').getByRole('button', { name: 'Pend.', exact: true }).click();
    await verdict('NO-GO');
    assert.match(await value('#verdictReasons'), /Trava obrigatória D2 ainda não validada/);
    await row('D2').getByRole('button', { name: 'Restr.', exact: true }).click();
    await verdict('NO-GO');
    await row('D2').getByRole('button', { name: 'OK', exact: true }).click();
    await row('D3').getByRole('button', { name: 'Pend.', exact: true }).click();
    await verdict('GO COM RESTRIÇÃO');

    await click('[data-tab=ppk]');
    await click('#modeRaw');
    await page.locator('#rawValues').fill('11,99; 12,01');
    await click('[data-tab=resumo]');
    const downloadPromise = page.waitForEvent('download');
    await click('#btnExportJson');
    const download = await downloadPromise;
    const exported = JSON.parse(await fs.readFile(await download.path(), 'utf8'));
    assert.equal(exported.decision, 'GO COM RESTRIÇÃO');
    assert.equal(exported.ppk.mean, 12);
    assert.ok(Math.abs(exported.ppk.std - Math.sqrt(0.0002)) < 1e-12);
    assert.deepEqual(errors, []);
    console.log('Demo OK: presets, raw invalid/valid, 30 readings, mandatory D2, noncritical restriction and JSON download.');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
