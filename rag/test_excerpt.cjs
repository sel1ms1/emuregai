// Test the actual pure excerpt functions from gui.html without a browser or model.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(path.join(__dirname, 'gui.html'), 'utf8');
const table = html.slice(html.indexOf('function completeClauses('), html.indexOf('function formattedCitation('));
const excerpt = html.slice(html.indexOf('function quoteSentences('), html.indexOf('function citationLink('));
const context = {};
vm.runInNewContext(table + excerpt, context);
const original = 'In the event of the grade point average of the students who have taken semester course load being 2.00 and above, all courses with satisfactory and/or probational grades are assigned a corresponding letter grade and all failed courses are given an ‘F’ grade. If the grade point average is less than 2.00, all courses with passing grades (C and above) are assigned a corresponding grade and all remaining ones receive an ‘F’ grade and are included in the calculation of the Cumulative Grade Point Average (CGPA).';
for (const question of ['what would happen if my cgpa is under 2',
                        'How are transferred grades converted if my GPA is below 2?']) {
  const selected = context.focusedExcerpt(original, question, {});
  assert(original.includes(selected), 'Excerpt must be an exact source substring');
  assert(selected.trim().startsWith('If the grade point average is less than 2.00,'),
         'A below-2 request must not show the opposite above-2 condition');
}
console.log('PASS: source-exact excerpts retain the requested below-2 condition');

const probation = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/probation_quote.json'), 'utf8'));
for (const question of ['what happens if i am on probation', 'What does probation mean for my registration?']) {
  const excerpts = context.focusedExcerpts(probation, question, {programme:'undergraduate'});
  assert.equal(excerpts.length, 2, 'Show the two related requirements together');
  assert(excerpts.every(s => probation.includes(s)), 'Every quote must remain source-exact');
  assert(excerpts[0].includes('repeat failed courses'), 'Include the primary repeat requirement');
  assert(excerpts[1].includes('will not be assigned a'), 'Include the new-course restriction');
  assert(excerpts[1].includes('eligible to retake'), 'Do not lose the restriction condition');
  assert(!excerpts.some(s => s.trim().startsWith('Students with such condition')),
         'Do not show an isolated limit that depends on an omitted antecedent');
}
console.log('PASS: probation excerpts preserve both obligations and their conditions');
