import { startApp, useFakePrisma } from './setup.js';
import assert from 'node:assert/strict';
import { test } from 'node:test';

test('registration is closed while no code is configured, whatever the client sends', async () => {
  process.env.REGISTRATION_CODE = '';
  useFakePrisma({}); // any query would throw
  const { createApp } = await import('../app.js');
  const { call, close } = await startApp(createApp());
  try {
    for (const registrationCode of [undefined, '', 'unit-code-2468', 'undefined']) {
      const res = await call('POST', '/auth/register', { body: { registrationCode } });
      assert.equal(res.status, 403);
      assert.equal(res.body.error?.code, 'REGISTRATION_CLOSED');
    }
  } finally {
    await close();
  }
});
