import { examples } from './examples.mjs';

const $ = selector => document.querySelector(selector);
const reference = $('#reference');
const answer = $('#answer');
const sample = $('#example');
const report = $('#report');
const highlights = $('#highlights');
const formats = $('#formats').textContent;
let output;
let pending;

function element(tag, text, className = '') {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function updateCounts() {
  $('#ref-size').textContent = reference.value.length.toLocaleString() + ' / 50,000';
  $('#answer-size').textContent = answer.value.length.toLocaleString() + ' / 5,000';
}

function resetReport() {
  pending?.abort();
  output = null;
  report.hidden = true;
  $('#claims').replaceChildren();
  $('#missing').replaceChildren();
  highlights.replaceChildren();
  $('#error').textContent = $('#status').textContent = $('#summary').textContent = '';
  $('#check').disabled = false;
  updateCounts();
}

// Edits, a second upload or a new example cancel the previous request.
async function request(path, body, type, message, onSuccess) {
  resetReport();
  const controller = new AbortController();
  pending = controller;
  $('#check').disabled = true;
  $('#status').textContent = message;
  try {
    const response = await fetch(path, {
      method: 'POST', headers: { 'Content-Type': type }, body, signal: controller.signal
    });
    const data = await response.json();
    if (!response.ok || data.error) throw new Error(data.error || 'The server could not process this request.');
    if (controller.signal.aborted) return;
    $('#status').textContent = '';
    onSuccess(data);
  } catch (error) {
    if (controller.signal.aborted) return;
    $('#status').textContent = '';
    $('#error').textContent = error instanceof TypeError || error instanceof SyntaxError
      ? 'Could not reach the checker. Check your connection and try again.' : error.message;
  } finally {
    if (pending === controller) {
      pending = null;
      $('#check').disabled = false;
    }
  }
}

function upload(file) {
  if (!file) return;
  if (!/\.(pdf|docx|txt)$/i.test(file.name) || file.size > 5 * 1024 * 1024) {
    $('#error').textContent = 'Choose a PDF, DOCX or TXT file up to 5 MiB.';
    return;
  }
  const extension = file.name.split('.').pop().toLowerCase();
  request('/api/extract?name=policy.' + extension, file, 'application/octet-stream',
    'Reading your document…', ({ text }) => {
      if (!text?.trim()) throw new Error('No selectable text found. Try a different file or paste the text.');
      if (text.length > reference.maxLength) throw new Error('The document exceeds 50,000 characters. Paste a shorter section.');
      reference.value = text;
      reference.scrollTop = 0;
      $('#formats').textContent = file.name;
      sample.value = '';
      updateCounts();
      $('#status').textContent = 'Document loaded. Review the text and enter the answer to check.';
    });
}

function hasEvidence(item) {
  return item.evidence && Number.isInteger(item.start) && Number.isInteger(item.end)
    && item.start >= 0 && item.end > item.start && item.end <= reference.value.length;
}

// A mirror behind the editable textarea paints the exact server-provided
// spans. Use text nodes so even pasted markup stays plain text.
function highlight(selected) {
  const text = reference.value;
  const items = selected ? [selected] : output.results.filter(hasEvidence).sort((a, b) => a.start - b.start);
  highlights.replaceChildren();
  let offset = 0;
  for (const item of items) {
    if (item.start < offset) continue;
    highlights.append(text.slice(offset, item.start), element('mark', text.slice(item.start, item.end), item.verdict));
    offset = item.end;
  }
  highlights.append(text.slice(offset) + '\n');
  if (selected) {
    const mark = highlights.querySelector('mark');
    reference.scrollTop = mark.offsetTop - reference.clientHeight / 3;
    reference.scrollIntoView({ block: 'nearest' });
  }
  highlights.scrollTop = reference.scrollTop;
}

function locateButton(item, number) {
  const button = element('button', 'Show in document', 'locate');
  button.setAttribute('aria-label', 'Show in document for claim ' + number);
  button.setAttribute('aria-controls', 'reference');
  button.setAttribute('aria-pressed', 'false');
  button.onclick = () => {
    const active = $('#claims [aria-pressed="true"]');
    active?.setAttribute('aria-pressed', 'false');
    if (active !== button) button.setAttribute('aria-pressed', 'true');
    highlight(active === button ? null : item);
  };
  return button;
}

function render(data) {
  output = data;
  const { results, missing, engine } = data;
  $('#count').textContent = results.length;
  $('#engine').textContent = 'Engine · ' + engine;
  for (const [index, item] of results.entries()) {
    const row = element('div', '', 'row');
    const claim = element('div', '', 'claim');
    claim.append(element('span', String(index + 1).padStart(2, '0')), element('div', item.claim));
    const verdict = element('div', '');
    verdict.append(element('span', item.verdict, 'badge ' + item.verdict));
    const source = element('div', '', 'source');
    if (item.evidence) {
      source.append(element('div', item.evidence));
      if (item.reason) source.append(element('small', item.reason));
      if (hasEvidence(item)) source.append(locateButton(item, index + 1));
    } else {
      source.append(element('div', item.reason, 'unmatched'));
      if (item.closest) source.append(element('small', 'Closest passage for review · ' + item.closest));
    }
    row.append(claim, verdict, source);
    $('#claims').append(row);
  }
  $('#missing').hidden = !missing.length;
  $('#missing').replaceChildren(element('b', 'Required facts missing or misstated'),
    ...missing.map(text => element('p', text)));
  highlight();
  report.hidden = false;
  $('#summary').textContent = `Claims checked ${results.length}. Missing requirements ${missing.length}.`;
}

function checkAnswer() {
  const body = JSON.stringify({ reference: reference.value, answer: answer.value });
  request('/api/check', body, 'application/json', 'Checking claims against the reference…', render);
}

function loadExample() {
  const item = examples[sample.value];
  reference.value = item.reference;
  answer.value = item.answer;
  $('#formats').textContent = formats;
  checkAnswer();
}

for (const [i, item] of examples.entries()) sample.add(new Option(item.name, i));
const custom = new Option('Custom text', '');
custom.disabled = true;
sample.add(custom);
sample.onchange = loadExample;
reference.onscroll = () => { highlights.scrollTop = reference.scrollTop; };
// The native maxlength behavior silently drops the end of long pasted policies.
reference.onpaste = answer.onpaste = event => {
  const field = event.target;
  const pasted = event.clipboardData.getData('text/plain').replace(/\r\n?/g, '\n');
  const remaining = field.value.length - (field.selectionEnd - field.selectionStart);
  if (remaining + pasted.length > field.maxLength) {
    event.preventDefault();
    $('#error').textContent = `Paste a shorter section. This field allows up to ${field.maxLength.toLocaleString()} characters.`;
  }
};
reference.oninput = answer.oninput = event => {
  if (event.target === reference) $('#formats').textContent = formats;
  sample.value = '';
  resetReport();
};
$('#upload').onclick = () => $('#file').click();
$('#file').onchange = event => {
  upload(event.target.files[0]);
  event.target.value = '';
};
const dropZone = $('#document');
dropZone.ondragover = event => {
  if (!event.dataTransfer.types.includes('Files')) return;
  event.preventDefault();
  dropZone.classList.add('dragging');
};
dropZone.ondragleave = () => dropZone.classList.remove('dragging');
dropZone.ondrop = event => {
  dropZone.classList.remove('dragging');
  if (!event.dataTransfer.files.length) return;
  event.preventDefault();
  upload(event.dataTransfer.files[0]);
};
$('form').onsubmit = event => {
  event.preventDefault();
  checkAnswer();
};
$('#clear').onclick = () => {
  reference.value = answer.value = sample.value = '';
  $('#formats').textContent = formats;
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
