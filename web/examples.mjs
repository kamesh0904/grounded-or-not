const policy = 'Standard shipping takes 3–5 business days. Returns are accepted within 30 days of delivery. Items must be unused.';

export const examples = [
  {
    name: 'Mixed answer',
    reference: policy,
    answer: 'Standard shipping takes 3 to 5 working days. Returns are accepted within 60 days of delivery. Exchanges are free.'
  },
  {
    name: 'Supported',
    reference: 'Members can pause their plan at no cost. Pauses last up to 90 days.',
    answer: 'Members can pause their plan free of charge and pauses last up to 90 days.'
  },
  {
    name: 'Unsupported',
    reference: 'Support is available by email. Replies take two business days.',
    answer: 'Support is available by phone. We offer live chat around the clock.'
  },
  {
    name: 'Contradiction',
    reference: 'Gift cards cannot be redeemed for cash.',
    answer: 'Gift cards can be redeemed for cash.'
  },
  {
    name: 'Off topic',
    reference: policy,
    answer: 'The museum opens at noon.'
  },
  {
    name: 'Missing fact',
    reference: 'Returns are accepted within 30 days.\n[required] A receipt is required.',
    answer: 'Returns are accepted within 30 days.'
  }
];
