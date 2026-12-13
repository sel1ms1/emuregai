const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const html = fs.readFileSync(path.join(__dirname, 'gui.html'), 'utf8');
const start = html.indexOf('function conversationHistory(');
const end = html.indexOf("$('questionForm').addEventListener", start);
const context = {};
vm.runInNewContext(html.slice(start, end), context);
const topic = 'Can I take a course together with its prerequisite?';
const clarification = 'Have you taken the prerequisite before, and what grade did you receive?';
const chat = [{role:'user', content:topic}, {role:'assistant', result:{
  status:'SEARCH_PREVIEW', message:'Preview only.', clarification,
  results:[{quote:'This source quotation must not become a student fact.'}]
}}];
const history = context.conversationHistory(chat);
assert.equal(history[0].content, topic);
assert(history[1].content.startsWith(clarification), 'Include the question actually shown to the student');
assert(!history[1].content.includes('student fact'), 'Do not treat retrieved source text as student facts');
assert.equal(context.conversationHistory([]).length,0,'A new chat must have no inherited facts');
chat.push({role:'user',content:'Write Python'}, {role:'assistant',result:{status:'OUT_OF_SCOPE',message:'Refused'}});
assert.equal(context.conversationHistory(chat).length,2,'Exclude both messages of a rejected turn');
chat.push({role:'user',content:'no i didnt take it but i am on my graduation term'});
assert.equal(context.conversationHistory(chat).at(-1).content,chat.at(-1).content,'Keep the student correction verbatim');
console.log('PASS: clarification history, original student facts, scope filtering, and empty new-chat history');
