# Grounded or not

A small, deterministic checker for support answers. Give it a policy and an answer. It returns one verdict per claim, with the policy wording behind each match or conflict.

## Run it

Use Node.js 22 or newer. No package installation, API keys or model downloads are needed.

```sh
node cli.mjs
```

This prints the policy, answer and verdicts for six [examples](web/examples.mjs). The first uses a shipping policy that allows returns within 30 days of delivery.

| Answer claim | Verdict | Why |
| --- | --- | --- |
| Standard shipping takes 3 to 5 working days. | Supported | The policy says “3–5 business days”. |
| Returns are accepted within 60 days of delivery. | Contradicted | The policy gives 30 days. |
| Exchanges are free. | Unsupported | The policy says nothing about exchanges. |

Try a mixed answer in one sentence. The return window is supported. The free replacement is unsupported.

```sh
node cli.mjs --text "Returns are accepted within 30 days." "You can return items within 30 days and get a free replacement."
```

Both `--text` and file input print JSON. Each result includes the original claim, a verdict, a reason and the supporting or conflicting passage. An unsupported claim has `evidence: null`.

| To do this | Run |
| --- | --- |
| Check two UTF-8 files and print JSON | `node cli.mjs reference.txt answer.txt` |
| Run the [tests](test/) | `node --test` |
| Try the browser demo at [localhost](http://127.0.0.1:5173) | `node server.mjs` |

The demo runs the same [check function](web/checker.mjs) in your browser. The server only serves static files. You can also import the function directly.

```js
import { check } from './web/checker.mjs';

const policy = 'Returns are accepted within 30 days.\n[required] A receipt is required.';
const { results, missing } = check(policy, 'Returns are accepted within 30 days.');
console.log(results[0].verdict); // supported
console.log(missing);            // ['A receipt is required.']
```

## How it decides

1. Split both inputs on sentence boundaries, line breaks and semicolons. Handle a few joined clauses, including shared subjects like “You can cancel and get a refund”. Keep common conditions like “if” attached.
2. Compare whole statements in order after normalizing case, punctuation, number formatting and a short list of equivalent expressions. An exact match after normalization is **supported**.
3. Flag a reversed negation or a single changed number in otherwise matching text as **contradicted**. Skip the number rule for expressions like “up to” or “at least” because two different bounds can both hold.
4. Everything else is **unsupported**, including off-topic claims. Word overlap can suggest a nearby passage for review. It never establishes support.

Start a reference line with `[required]` to mark its facts as mandatory. The `missing` list includes required facts that have no supported match, even if the answer mentions them incorrectly. This lets the policy author decide what matters for a particular question.

## Where it fails and what I'd change

The checker misses paraphrases outside its small rule set. For example, “We cover the cost of postage” and “Shipping is free” could convey the same policy. It also reads sentences in isolation. If the policy says “Shipping is free. This applies only to members.” the first sentence alone can lead to a misleading supported verdict.

I'd change how it handles exceptions first. I'd test policies with restrictions in the next sentence and keep those restrictions with the evidence. A missed match can be reviewed, but a false positive can send a customer a promise the business never made.

## How I checked it

I used Codex to build the CLI and run the examples. Trying a numbered policy exposed a bug where `1.` got its own verdict. A second check exposed the mixed sentence above, where one invented promise hid the valid return window. Both cases now have regression tests. The tests also check that dropping a condition, changing a fee or reversing who pays whom cannot pass as supported.

## Optional Google Cloud Run deployment

From a signed-in Google Cloud CLI with a billing-enabled project selected, run the following command. It creates a public service and can incur build, storage and hosting charges.

```sh
gcloud run deploy grounded-or-not --source . --region asia-south1 --allow-unauthenticated --min 0 --max 1
```

The [Dockerfile](Dockerfile) runs the static server on the port supplied by Cloud Run. The [.gcloudignore](.gcloudignore) limits the source upload to the server, web assets and Dockerfile.
