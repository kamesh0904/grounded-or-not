import { readFileSync } from 'node:fs';
import { check } from './web/checker.mjs';
import { examples } from './web/examples.mjs';

const args = process.argv.slice(2);
try {
  if (!args.length) {
    for (const { name, reference, answer } of examples) {
      console.log(name);
      console.log(JSON.stringify(check(reference, answer), null, 2));
    }
  } else if (args.length === 2) {
    const [reference, answer] = args.map(path => readFileSync(path, 'utf8'));
    console.log(JSON.stringify(check(reference, answer), null, 2));
  } else {
    throw new Error('Usage: node cli.mjs [reference.txt answer.txt]');
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
