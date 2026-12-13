const fs=require('fs'),vm=require('vm'),assert=require('assert/strict');
const html=fs.readFileSync(require('path').join(__dirname,'gui.html'),'utf8');const i=html.indexOf('function officialLocation');const j=html.indexOf('\nfunction groupedCitations',i);
const c={};vm.runInNewContext(html.slice(i,j),c);
assert.equal(c.officialLocation({source_article:'8',source_clause:'(2)',source_heading:'Prerequisite Courses · Article 8 · (2)'}),'Art. 8 (2)');
assert.equal(c.officialLocation({source_article:'1',source_clause:'(A)',source_heading:'Temporary Article · Article 1 · (A)'}),'Temporary Art. 1 (A)');
assert.equal(c.officialLocation({}),'');console.log('PASS: official location labels');
{
  const i2=html.indexOf('function withoutLeadingClause');const j2=html.indexOf('\n',i2);const c2={};vm.runInNewContext(html.slice(i2,j2),c2);
  assert.equal(c2.withoutLeadingClause('(9)        For any reason, students can withdraw','(9)'),'For any reason, students can withdraw');
  assert.equal(c2.withoutLeadingClause('( 1). Apart from the tuition fees','(1)'),'Apart from the tuition fees');
  assert.equal(c2.withoutLeadingClause('Students in (9) cases','(9)'),'Students in (9) cases');
  assert.equal(c2.withoutLeadingClause('(2) text','(5)(a)'),'(2) text');
  console.log('PASS: clause number not repeated after the location label');
}
{
  const i3=html.indexOf('function officialLocation');const j3=html.indexOf('\nfunction groupedCitations',i3);const c3={};vm.runInNewContext(html.slice(i3,j3),c3);
  // One cell holds Article 21 clauses (1)-(11); the excerpt shown is clause (5).
  assert.equal(c3.officialLocation({source_article:'21',source_clause:''},'(5) Students enrolled in an undergraduate'),'Art. 21 (5)');
  assert.equal(c3.officialLocation({source_article:'6',source_clause:'(5)(A)'},'Cheating or helping'),'Art. 6 (5)(A)');
  console.log('PASS: label follows the clause number printed in the excerpt');
}
{
  const i4=html.indexOf('function missingEatFacts');const j4=html.indexOf('\n',i4);const c4={};vm.runInNewContext(html.slice(i4,j4),c4);
  // Reported: the question was asked again after "my cgpa is 1.4 and this is my 6th semester".
  assert.equal(c4.missingEatFacts('what cgpa gets you dismissed \n my cgpa is 1.4 and this is my 6th semester'),'');
  assert.match(c4.missingEatFacts('my cgpa is 1.4'),/Actual Term/);
  assert.match(c4.missingEatFacts('I am in my 5th semester, what cgpa do I need'),/exact CGPA\.$/);
  assert.match(c4.missingEatFacts('what cgpa gets you dismissed'),/exact CGPA and Actual Term/);
  console.log('PASS: EAT question only asks for facts not yet given');
}
{
  const i5=html.indexOf('function passageTitle');const j5=html.indexOf('\n',i5);const c5={};vm.runInNewContext(html.slice(i5,j5),c5);
  // Reported: a GPA rule for the martyrs' children scholarship looked like a rule for every scholarship.
  assert.equal(c5.passageTitle('\r\n  SCHOLARSHIPS FOR THE CHILDREN OF MARTYRS AND VETERANS (TRNC)\r\n  Children of those who are recognized'),'SCHOLARSHIPS FOR THE CHILDREN OF MARTYRS AND VETERANS (TRNC)');
  assert.equal(c5.passageTitle('EASTERN MEDITERRANEAN UNIVERSITY – INCENTIVE SCHOLARSHIP – 1 This scholarship is awarded'),'EASTERN MEDITERRANEAN UNIVERSITY – INCENTIVE SCHOLARSHIP – 1');
  assert.equal(c5.passageTitle('In order to register for a course that has a pre-requisite'),'');
  assert.equal(c5.passageTitle('(1) Students can take courses'),'');
  console.log('PASS: category title shown with an excerpt taken from inside a passage');
}
