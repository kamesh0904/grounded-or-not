import test from 'node:test';
import assert from 'node:assert/strict';
import { check } from '../web/checker.mjs';
import { examples } from '../web/examples.mjs';

const expected = {
  'Mixed answer': ['supported', 'contradicted', 'unsupported'],
  'Supported': ['supported', 'supported'],
  'Unsupported': ['unsupported', 'unsupported'],
  'Contradiction': ['contradicted'],
  'Off topic': ['unsupported'],
  'Missing fact': ['supported']
};

for (const { name, reference, answer } of examples) {
  test(name, () => {
    const { results, missing } = check(reference, answer);
    assert.deepEqual(results.map(r => r.verdict), expected[name]);
    assert.deepEqual(missing, name === 'Missing fact' ? ['A receipt is required.'] : []);
    for (const result of results) {
      if (result.verdict === 'unsupported') assert.equal(result.evidence, null);
      else assert.ok(reference.includes(result.evidence));
    }
  });
}

test('a changed decimal amount conflicts with the exact fee', () => {
  const reference = 'Delivery costs $4.95.';
  const { results } = check(reference, 'Delivery costs $4.50.');
  assert.equal(results[0].verdict, 'contradicted');
  assert.equal(results[0].evidence, reference);
});

test('formatting a price differently does not change its value', () => {
  const { results } = check('Setup costs $1,000.00.', 'Setup costs $1000.');
  assert.equal(results[0].verdict, 'supported');
});

test('similar words cannot hide a dropped condition, added promise or reversed roles', () => {
  for (const [reference, answer] of [
    ['Shipping is free if you spend $50.', 'Shipping is free.'],
    ['Delivery takes 3 days.', 'Delivery takes 3 business days.'],
    ['The seller pays the buyer.', 'The buyer pays the seller.'],
    ['Refunds may take 5 days.', 'Refunds will take 5 days.']
  ]) {
    const [result] = check(reference, answer).results;
    assert.equal(result.verdict, 'unsupported');
    assert.equal(result.closest, reference);
  }
});

test('a list stays together and a contradicted requirement is still missing', () => {
  const { results, missing } = check('[required] Bags and shoes are allowed.', "Bags and shoes aren't permitted.");
  assert.deepEqual(results.map(r => r.verdict), ['contradicted']);
  assert.deepEqual(missing, ['Bags and shoes are allowed.']);
});

test('empty inputs fail clearly', () => {
  assert.throws(() => check('', 'Hello'), /reference/);
  assert.throws(() => check('Policy', '   '), /answer/);
});
