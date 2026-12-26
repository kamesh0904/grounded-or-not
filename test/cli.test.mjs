import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const cli = fileURLToPath(new URL('../cli.mjs', import.meta.url));
const run = (...args) => spawnSync(process.execPath, [cli, ...args], { encoding: 'utf8' });

test('inline text returns JSON for each claim', () => {
  const result = run('--text', 'Repairs are free.', 'Repairs are free. Pickup is free.');
  assert.equal(result.status, 0, result.stderr);
  const { results } = JSON.parse(result.stdout);
  assert.deepEqual(results.map(r => r.verdict), ['supported', 'unsupported']);
});

test('a missing answer shows usage and exits with an error', () => {
  const result = run('--text', 'Repairs are free.');
  assert.equal(result.status, 1);
  assert.match(result.stderr, /Usage/);
  assert.equal(result.stdout, '');
});
