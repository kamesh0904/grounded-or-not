import { readFileSync } from 'node:fs';
import { check } from './baseline/checker.mjs';
import { examples } from './web/examples.mjs';

const usage = `Usage:
  node cli.mjs                                Run all examples
  node cli.mjs --text "policy" "answer"       Check two strings
  node cli.mjs reference.txt answer.txt       Check two UTF-8 files`;

function demo({ name, reference, answer }) {
  const { results, missing } = check(reference, answer);
  console.log(`\n# ${name}\nPolicy  ${reference}\nAnswer  ${answer}`);
  for (const { claim, verdict, evidence, closest } of results) {
    console.log(`  [${verdict}] ${claim}`);
    if (evidence) console.log(`    Evidence  ${evidence}`);
    if (closest) console.log(`    Closest passage for review  ${closest}`);
  }
  for (const text of missing) console.log(`  [missing] ${text}`);
}

const args = process.argv.slice(2);
try {
  if (!args.length) {
    examples.forEach(demo);
  } else if (args[0] === '--help') {
    console.log(usage);
  } else {
    const inline = args[0] === '--text';
    if (args.length !== (inline ? 3 : 2)) throw new Error(usage);
    const [reference, answer] = inline ? args.slice(1) : args.map(path => readFileSync(path, 'utf8'));
    console.log(JSON.stringify(check(reference, answer), null, 2));
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
