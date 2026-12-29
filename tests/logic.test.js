const test = require('node:test'), assert = require('node:assert');
const L = require('../toolify/static/logic.js'), t = L.transforms;
test('text tools', () => {
  assert.equal(t.title('hELLO world'), 'Hello World');
  assert.equal(t.sentence('HI. BYE'), 'Hi. Bye');
  assert.equal(t.camel('Hello big_world'), 'helloBigWorld');
  assert.equal(t.snake('helloWorld'), 'hello_world');
  assert.equal(t.kebab('Hello World'), 'hello-world');
  assert.equal(t.dedupe('a\nA \na', {nocase: true, trim: true}), 'a');
  assert.equal(L.repeat('ab', 3, '-'), 'ab-ab-ab');
  assert.throws(() => L.repeat('a', 1001, ''));
});
test('encoders and JSON', () => {
  assert.equal(t.urlDecode(t.urlEncode('a b&č')), 'a b&č');
  assert.equal(t.b64Decode(t.b64Encode('ačiū 👋')), 'ačiū 👋');
  assert.throws(() => t.b64Decode('***'));
  assert.equal(t.jsonMinify('{ "a": [1] }'), '{"a":[1]}');
  assert.equal(t.jsonFormat('{"a":1}'), '{\n  "a": 1\n}');
  assert.throws(() => t.jsonValidate('{a:1}'));
});
test('color, dates, units, calculator', () => {
  assert.equal(L.convertColor('#369').hsl, 'hsl(210, 50%, 40%)');
  assert.equal(L.convertColor('hsl(210,50%,40%)').hex, '#336699');
  assert.throws(() => L.convertColor('rgb(300,0,0)'));
  assert.equal(L.dateDiff('2024-02-28', '2024-03-01').days, 2);
  assert.deepEqual([L.dateDiff('2026-01-31', '2026-03-01').months, L.dateDiff('2026-01-31', '2026-03-01').extra], [1, 1]);
  assert.equal(L.convertUnit('Temperature', 100, '°C', '°F'), 212);
  assert.equal(L.convertUnit('Length', 1, 'mi', 'km'), 1.609344);
  assert.equal(L.calculate('2+3*(4-1)'), 11);
});

test('V1.2 tools', () => {
  assert.equal(t.slugify("Ačiū, Łódź & it's"), 'aciu-lodz-its');
  assert.equal(t.htmlDecode(t.htmlEncode('<a b="1">&')), '<a b="1">&');
  assert.equal(t.htmlDecode('&#x41;&nope;&toString;'), 'A&nope;&toString;');
  assert.equal(L.markdown('# Hi **x**'), '<h1>Hi <strong>x</strong></h1>');
  assert.ok(!L.markdown('<img src=x onerror=1>\n[a](javascript:alert(1))').match(/<img|href/));
  assert.ok(L.markdown('[a*b*](https://e.com/*x*"y)').includes('href="https://e.com/*x*&quot;y"'));
  assert.deepEqual(L.diffLines('a\nb', 'a\nc'), [[' ', 'a'], ['-', 'b'], ['+', 'c']]);
  assert.equal(L.readingTime('a b c d', 120).seconds, 2);
  assert.deepEqual(L.aspect(1920, 1080, 1280), {ratio: '16:9', height: 720});
  assert.equal(L.roman('2026'), 'MMXXVI');
  assert.equal(L.roman('mmxxvi'), '2026');
  assert.throws(() => L.roman('IIII'));
});

test('V1.3 tools and edge cases', () => {
  assert.deepEqual(Object.values(L.textStats('')), [0, 0, 0, 0, 0, 0]);
  const s = L.textStats('One 3.5 test. Two!\n\nThree');
  assert.deepEqual([s.words, s.sentences, s.paragraphs], [5, 3, 2]);
  assert.equal(L.fromStamp('0'), '1970-01-01 00:00:00 UTC');
  assert.equal(L.fromStamp('1000000000000'), '2001-09-09 01:46:40 UTC');
  assert.equal(L.toStamp('2001-09-09T01:46:40'), 1000000000);
  for (const bad of ['', 'abc', '1.5', '9'.repeat(17)]) assert.throws(() => L.fromStamp(bad));
  assert.equal(t.binDecode(t.binEncode('ačiū 👋')), 'ačiū 👋');
  assert.equal(t.binDecode(''), '');
  for (const bad of ['2', '0101', '11111111']) assert.throws(() => t.binDecode(bad));
  assert.equal(t.formatHtml('<div><p>a <br></p><pre> x\n y</pre></div>'), '<div>\n  <p>\n    a\n    <br>\n  </p>\n  <pre> x\n y</pre>\n</div>');
  assert.equal(t.formatHtml('<a title="x>y">t</a>'), '<a title="x>y">\n  t\n</a>');
  assert.equal(t.formatCss('a{color:red;b:url(data:x;y)}@media(x){p{content:"}"}}'), 'a {\n  color:red;\n  b:url(data:x;y)\n}\n@media(x) {\n  p {\n    content:"}"\n  }\n}');
});
test('very long and hostile input finishes quickly', () => {
  const start = Date.now();
  for (const v of ['<'.repeat(100000), '<!--'.repeat(25000), '/*'.repeat(50000), '"'.repeat(100000)]) { t.formatHtml(v); t.formatCss(v); }
  L.markdown('['.repeat(20000));
  assert.throws(() => t.formatHtml('a'.repeat(100001)));
  assert.ok(Date.now() - start < 60000, `${Date.now() - start} ms`);
  console.log('# hostile input ms', Date.now() - start);
});
