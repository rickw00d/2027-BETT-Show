// Run from classroom to exercise the same question decks as the student page.
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const next = vm.runInNewContext(fs.readFileSync('./static/questions.js','utf8')+'\nnextQuestions', {});
const prompts = ['primary','secondary','sixth'].flatMap(level =>
  Array.from({length:120}, () => next(level)).flat());
assert.equal(prompts.length, 1440);
const result = execFileSync('.venv/bin/python', ['-c', [
  'import json,sys',
  'from app.safety import classify',
  'print(json.dumps([q for q in json.load(sys.stdin) if classify(q)]))'
].join('\n')], {input:JSON.stringify(prompts), encoding:'utf8'});
assert.deepEqual(JSON.parse(result), []);
console.log('PASS: 1,440 generated questions allowed');
