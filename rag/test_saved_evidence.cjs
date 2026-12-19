const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const html = fs.readFileSync(path.join(__dirname, 'gui.html'), 'utf8');
const context = vm.createContext({});
for (const [first, next] of [
  ['function missingEatFacts', 'function groupedCitations'],
  ['function conversationHistory', "$('questionForm').addEventListener"],
]) {
  const start = html.indexOf(first);
  vm.runInContext(html.slice(start, html.indexOf(next, start)), context);
}

const excerpt = 'The transcript shows W.';
const item = {quote: '📄 Article text. ' + excerpt, excerpts: [excerpt]};
const result = {status: 'SEARCH_PREVIEW', results: [item]};
result.presentation = context.newPresentation(result, 'I am in my eighth actual term.', 'undergraduate');
const restored = JSON.parse(JSON.stringify(result));
assert.equal(restored.presentation.actualTerm, 8);
assert.equal(restored.presentation.programme, 'undergraduate');
assert.equal(context.savedExcerpts(restored.results[0]).join(), excerpt);
const history = context.conversationHistory([{role: 'assistant', result: restored}]);
assert.equal(history[0].content, 'Source evidence: ' + excerpt);
const legacy = {status: 'ANSWER', citations: [{quote: excerpt}]};
const before = JSON.stringify(legacy);
context.conversationHistory([{role: 'assistant', result: legacy}]);
assert.equal(JSON.stringify(legacy), before);
console.log('PASS: exact saved excerpts, EAT selection, and legacy reply data');
