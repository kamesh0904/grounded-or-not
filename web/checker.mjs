// Split independent statements without cutting decimals or lists like "bags and shoes".
function statements(text) {
  return text.split(/(?:\r?\n|;|(?<=[.!?])\s+)+/)
    .map(line => line.replace(/^\s*(?:[-*•]|\d+[.)])\s+/, '').trim())
    .filter(Boolean)
    .flatMap(line => {
      if (/\b(if|unless|when|only|provided|except|until)\b/i.test(line)) return [line];
      const verb = /\S+\s+(?:is|are|can|will|must|may|takes?|lasts?|costs?|ships?|requires?|includes?|does|do|has|have)\b/i;
      const parts = line.split(/(,?\s+(?:and|but|however,?)\s+)/i);
      const clauses = [parts[0]];
      for (let i = 1; i < parts.length; i += 2) {
        if (verb.test(clauses.at(-1)) && verb.test(parts[i + 1])) {
          clauses.push(parts[i + 1]);
        } else {
          clauses[clauses.length - 1] += parts[i] + parts[i + 1];
        }
      }
      return clauses;
    });
}

// Keep order, numbers, currencies, units and qualifiers. Only rewrite a few
// common policy expressions where the wording is interchangeable.
function normalize(text) {
  return text.toLowerCase()
    .replace(/[’]/g, "'").replace(/[–—]/g, '-')
    .replace(/\bcan't\b|\bcannot\b/g, 'can not')
    .replace(/\bwon't\b/g, 'will not')
    .replace(/\b(is|are|do|does|must)n't\b/g, '$1 not')
    .replace(/\b(\d+)\s*-\s*(\d+)\b/g, '$1 to $2')
    .replace(/\b(?:at no (?:cost|charge)|free of charge)\b/g, 'free')
    .replace(/\bworking days\b/g, 'business days')
    .replace(/\bpermitted\b/g, 'allowed')
    .replace(/[.!]+$/, '')
    .replace(/(?<=\d),(?=\d{3}\b)/g, '').replace(/,/g, ' ')
    .replace(/\b(\d+)\.(\d*?)0+\b/g, (_, whole, fraction) =>
      fraction ? whole + '.' + fraction : whole)
    .replace(/\s+/g, ' ').trim();
}

function fact(text) {
  const key = normalize(text);
  return { text, key, words: new Set(key.split(' ')) };
}

function conflict(a, b) {
  // Only call a conflict when everything else matches.
  const positive = s => s.replace(/\b(is|are|do|does|can|will|may|must) not /, '$1 ');
  if (positive(a) === b || positive(b) === a) return 'The claim reverses the policy’s wording.';
  const numbers = /\d+(?:\.\d+)?/g;
  if (a.match(numbers)?.length === 1 && b.match(numbers)?.length === 1 &&
      a.replace(numbers, '#') === b.replace(numbers, '#')) {
    return 'The stated number differs from the policy.';
  }
}

// Word overlap selects a passage for human review. It can never confer support.
function closest(claim, facts) {
  let best = null;
  let score = 0;
  for (const f of facts) {
    let common = 0;
    for (const word of claim.words) {
      if (!/^(a|the|is|are|of|to|for|can|you|and|in|on|not|within|all)$/.test(word)
          && f.words.has(word)) common++;
    }
    const similarity = common / (claim.words.size + f.words.size);
    if (similarity > score) {
      score = similarity;
      best = f.text;
    }
  }
  return best;
}

export function check(reference, answer) {
  if (typeof reference !== 'string' || typeof answer !== 'string' ||
      !reference.trim() || !answer.trim()) throw new Error('Enter both a reference and an answer.');

  const facts = reference.split(/\r?\n/).flatMap(line => {
    const required = /^\s*\[required\]\s*/i;
    return statements(line.replace(required, '')).map(text => ({
      ...fact(text), required: required.test(line)
    }));
  });
  const claims = statements(answer).map(fact);
  if (!facts.length || !claims.length) throw new Error('Each input needs at least one statement.');

  const results = claims.map(claim => {
    const match = facts.find(f => f.key === claim.key);
    if (match) return {
      claim: claim.text, verdict: 'supported', evidence: match.text,
      reason: 'Matches the reference after normalizing the wording.'
    };
    for (const f of facts) {
      const reason = conflict(claim.key, f.key);
      if (reason) return { claim: claim.text, verdict: 'contradicted', evidence: f.text, reason };
    }
    return {
      claim: claim.text, verdict: 'unsupported', evidence: null,
      closest: closest(claim, facts), reason: 'No matching statement in the reference.'
    };
  });
  const missing = facts.filter(f => f.required && !claims.some(c => c.key === f.key))
    .map(f => f.text);
  return { results, missing };
}
