import { check } from './checker.mjs';
import { examples } from './examples.mjs';

const $ = selector => document.querySelector(selector);
const reference = $('#reference');
const answer = $('#answer');
const sample = $('#example');
const report = $('#report');
let output;

function element(tag, text, className = '') {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function render() {
  $('#error').textContent = '';
  try {
    output = check(reference.value, answer.value);
  } catch (error) {
    report.hidden = true;
    $('#error').textContent = error.message;
    return;
  }
  const { results, missing } = output;
  $('#count').textContent = results.length;
  $('#claims').replaceChildren();
  for (const [index, item] of results.entries()) {
    const row = element('div', '', 'row');
    const claim = element('div', '', 'claim');
    claim.append(element('span', String(index + 1).padStart(2, '0')), element('div', item.claim));
    const verdict = element('div', '');
    verdict.append(element('span', item.verdict, 'badge ' + item.verdict));
    const source = element('div', '', 'source');
    if (item.evidence) {
      source.append(element('div', item.evidence));
      if (item.verdict === 'contradicted') source.append(element('small', item.reason));
    } else {
      source.append(element('div', item.reason, 'unmatched'));
      if (item.closest) source.append(element('small', 'Closest passage · ' + item.closest));
    }
    row.append(claim, verdict, source);
    $('#claims').append(row);
  }
  $('#missing').hidden = !missing.length;
  $('#missing').replaceChildren(element('b', 'Required facts missing or misstated'),
    ...missing.map(text => element('p', text)));
  report.hidden = false;
}

function loadExample() {
  const item = examples[sample.value];
  reference.value = item.reference;
  answer.value = item.answer;
  render();
}

function resetReport() {
  sample.value = '';
  report.hidden = true;
  $('#error').textContent = '';
}

for (const [i, item] of examples.entries()) sample.add(new Option(item.name, i));
const custom = new Option('Custom text', '');
custom.disabled = true;
sample.add(custom);
sample.onchange = loadExample;
$('form').oninput = resetReport;
$('form').onsubmit = event => {
  event.preventDefault();
  render();
};
$('#clear').onclick = () => {
  reference.value = answer.value = '';
  resetReport();
  reference.focus();
};
$('#copy').onclick = async () => {
  try {
    await navigator.clipboard.writeText(JSON.stringify(output, null, 2));
    $('#copy span').textContent = 'Copied!';
  } catch {
    $('#copy span').textContent = 'Copy unavailable';
  }
  setTimeout(() => { $('#copy span').textContent = 'Copy JSON'; }, 1800);
};
$('#guide').onclick = () => $('dialog').showModal();
$('#close').onclick = () => $('dialog').close();
loadExample();
