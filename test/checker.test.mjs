import test from 'node:test';
import assert from 'node:assert/strict';
import { check } from '../baseline/checker.mjs';
import { examples } from '../web/examples.mjs';

const expected = {
  'Mixed answer': ['supported', 'contradicted', 'unsupported'],
  'Supported': ['supported', 'supported'],
  'Unsupported': ['unsupported', 'unsupported'],
  'Contradiction': ['contradicted'],
  'Off topic': ['unsupported'],
  'Missing fact': ['supported'],
  'Paraphrase': ['unsupported', 'unsupported'] // Baseline has no semantic model.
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

test('numbered bullets are neither claims nor required facts', () => {
  const policy = '[required] 1. Shipping is free.\n[required] 2. A receipt is required.';
  const { results, missing } = check(policy, '1. Shipping is free. 2. Returns are free.');
  assert.deepEqual(results.map(r => r.claim), ['Shipping is free.', 'Returns are free.']);
  assert.deepEqual(missing, ['A receipt is required.']);
});

test('separates a valid return window from an invented promise in the same sentence', () => {
  const policy = '[required] Returns are accepted within 30 days.';
  const { results, missing } = check(policy, 'You can return items within 30 days and get a free replacement.');
  assert.deepEqual(results.map(r => r.verdict), ['supported', 'unsupported']);
  assert.equal(results[0].evidence, 'Returns are accepted within 30 days.');
  assert.equal(results[1].claim, 'get a free replacement.');
  assert.deepEqual(missing, []);
});

test('a shared subject carries over, but a condition stays attached', () => {
  const policy = 'You can cancel your order. You can get a refund.';
  assert.deepEqual(check(policy, 'You can cancel your order and get a refund.').results
    .map(r => r.verdict), ['supported', 'supported']);
  const separate = 'You can cancel your order and return shipping is free.';
  assert.deepEqual(check(policy + ' Return shipping is free.', separate).results
    .map(r => r.verdict), ['supported', 'supported']);
  const conditional = 'You can cancel your order and get a refund if the order has not shipped.';
  assert.equal(check(conditional, 'You can cancel your order.').results[0].verdict, 'unsupported');
});

test('a refund exclusion contradicts a promise to refund shipping', () => {
  const { results } = check('Shipping is non-refundable.', 'Shipping is refundable.');
  assert.equal(results[0].verdict, 'contradicted');
});

test('different bounds need review even when the rest of the statement matches', () => {
  for (const policy of ['Delivery takes up to 5 days.', 'Spend at least $5.', 'Shipping is free on orders over $5.']) {
    const [result] = check(policy, policy.replace('5', '4')).results;
    assert.equal(result.verdict, 'unsupported');
    assert.equal(result.closest, policy);
  }
});
