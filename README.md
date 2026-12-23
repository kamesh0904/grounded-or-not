# Grounded or not

A small, deterministic checker for support answers. Give it a policy and an answer. It returns one verdict per claim, with the policy wording behind each match or conflict.

## Run it

Use Node.js 22 or newer. No package installation, API keys or model downloads are needed.

```sh
node cli.mjs
```

This runs all six [examples](web/examples.mjs). The first uses a shipping policy that allows returns within 30 days of delivery.

| Answer claim | Verdict | Why |
| --- | --- | --- |
| Standard shipping takes 3 to 5 working days. | Supported | The policy says “3–5 business days”. |
| Returns are accepted within 60 days of delivery. | Contradicted | The policy gives 30 days. |
| Exchanges are free. | Unsupported | The policy says nothing about exchanges. |

| To do this | Run |
| --- | --- |
| Check two UTF-8 files and print JSON | `node cli.mjs reference.txt answer.txt` |
| Run the [tests](test/checker.test.mjs) | `node --test` |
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

1. Split both inputs on sentence boundaries, line breaks and semicolons. Split a few joined clauses when both sides contain a recognizable verb. Keep conditional sentences together.
2. Compare whole statements in order after normalizing case, punctuation, number formatting and a short list of equivalent expressions. An exact match after normalization is **supported**.
3. If only a negation or a single number changes, flag the claim as **contradicted**.
4. Everything else is **unsupported**, including off-topic claims. Word overlap can suggest a nearby passage for review. It never establishes support.

Start a reference line with `[required]` to mark its facts as mandatory. The `missing` list includes required facts that have no supported match, even if the answer mentions them incorrectly. This lets the policy author decide what matters for a particular question.

## Where it fails and what I'd change

“Send it back within a month” can be a reasonable paraphrase of “Returns are accepted within 30 days”, but this checker will flag it for review. It can also overstate a conflict. If a policy says “Delivery takes up to 5 days”, a claim of “up to 4 days” makes a stronger promise that the policy doesn't establish. The number rule treats that as a contradiction. Abbreviations and long sentences with several conditions can also confuse the splitter.

I'd start by testing pairs of exact amounts, upper bounds and lower bounds. Then I'd make the number rule compare those bounds, so it can distinguish an unsupported promise from an incompatible fee.

## Optional Google Cloud Run deployment

From a signed-in Google Cloud CLI with a billing-enabled project selected, run the following command. It creates a public service and can incur build, storage and hosting charges.

```sh
gcloud run deploy grounded-or-not --source . --region asia-south1 --allow-unauthenticated --min 0 --max 1
```

The [Dockerfile](Dockerfile) runs the static server on the port supplied by Cloud Run. The [.gcloudignore](.gcloudignore) limits the source upload to the server, web assets and Dockerfile.
