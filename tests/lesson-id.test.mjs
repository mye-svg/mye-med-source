/* Tests for the lesson-id matchers in the app's js/app.js.
   Run: node tests/lesson-id.test.mjs /tmp/d_drama/js/app.js
   (point it at the SERVED file; the repo's copy of app.js is behind the deploy tree)

   Why these exist: on 17 Dec the first unnumbered lesson (id "U1") was written for msk ch3 p1.
   The app compared lesson ids with unary plus everywhere. +"U1" is NaN, NaN equals nothing, so a
   video or a lesson-map note for such a lesson would never appear - and it would never appear as
   an error either. These assertions fail on the old code and pass on the new. */
import { readFileSync } from 'node:fs';

const appPath = process.argv[2] || '/tmp/d_drama/js/app.js';
const src = readFileSync(appPath, 'utf8');

function sliceFn(name) {
  const at = src.indexOf('function ' + name + '(');
  if (at < 0) throw new Error('function ' + name + ' not found in ' + appPath);
  let i = src.indexOf('{', at), depth = 0;
  for (; i < src.length; i++) {
    if (src[i] === '{') depth++;
    else if (src[i] === '}') { depth--; if (depth === 0) return src.slice(at, i + 1); }
  }
  throw new Error('unbalanced braces around ' + name);
}
const { lidEq, lessonIdOf } = new Function(sliceFn('lidEq') + '\n' + sliceFn('lessonIdOf') +
  '\nreturn { lidEq, lessonIdOf };')();

let pass = 0, fail = 0;
const ok = (cond, what) => { if (cond) { pass++; } else { fail++; console.log('  FAIL ' + what); } };

// --- the fault itself: the old comparison cannot match an unnumbered id
ok((+'U1') !== (+'U1'), 'unary plus on U1 is NaN, so the old numeric compare never matches');
ok(!(/\/L(\d+)[_]/i.exec('Lessons/LU1_Osteochondrosis_EN.pdf')), 'old file-name regex finds no number in LU1');

// --- lidEq: string first, number second
ok(lidEq('U1', 'U1') === true, 'U1 matches U1');
ok(lidEq(3, '3') === true, 'number 3 matches string "3"');
ok(lidEq('3', 3) === true, 'string "3" matches number 3');
ok(lidEq('U1', 3) === false, 'U1 does not match 3');
ok(lidEq(undefined, 1) === false, 'undefined matches nothing');
ok(lidEq(null, '1') === false, 'null matches nothing');
ok(lidEq('u1', 'U1') === false, 'ids are compared as given, not case-folded');

// --- lessonIdOf: from the row, then the file name, never the position
ok(lessonIdOf({ n: 'U1' }, 'Lessons/LU1_Osteochondrosis_EN.pdf') === 'U1', 'id read from the row');
ok(lessonIdOf({ n: 5 }, 'Lessons/L05_x_EN.pdf') === '5', 'numeric id read from the row');
ok(lessonIdOf({}, 'Lessons/L03_Dietary_Lipids_EN.pdf') === '03', 'id read from the file name when the row has none');
ok(lessonIdOf({}, 'Lessons/LU1_Osteochondrosis_EN.pdf') === 'U1', 'unnumbered id read from the file name');
ok(lessonIdOf({}, 'anything.pdf') === null, 'unreadable id returns null rather than a guess');
ok(lessonIdOf({ n: '' }, 'anything.pdf') === null, 'empty id is not an id');

// --- the sheet must not fall back to the row position any more
ok(!src.includes('__soonHas(pk,__sn||(li+1))'), 'the soon gate no longer falls back to the row position');
ok(src.includes('lessonIdOf(L,f)'), 'the sheet reads the id through lessonIdOf');

console.log((fail ? 'FAILED' : 'PASSED') + ' ' + pass + '/' + (pass + fail) + ' against ' + appPath);
process.exit(fail ? 1 : 0);
