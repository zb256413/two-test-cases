import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { rows } from './rows.mjs';

const read = file => JSON.parse(readFileSync(new URL(file, import.meta.url), 'utf8'));
const truth = read('truth.json');
const parse = (parts, options) => Array.fromAsync(rows(parts, options));
const bytesOf = text => Array.from(Buffer.from(text), byte => Buffer.of(byte));

test('all 115 Python reference records match uncut and one byte at a time', async () => {
  let records = 0;
  for (const [name, example] of Object.entries(truth)) {
    assert.deepEqual(await parse([Buffer.from(example.wire)]), example.rows, name);
    const pieces = bytesOf(example.wire).flatMap(b => [Buffer.alloc(0), b]);
    assert.deepEqual(await parse(pieces), example.rows, name);
    records += example.rows.length;
  }
  assert.equal(records, 115);
});

test('all 1,238 individual internal cuts of the ten examples preserve every cell', async () => {
  let checked = 0;
  for (const [name, example] of Object.entries(truth)) {
    const input = Buffer.from(example.wire);
    for (let i = 1; i < input.length; i++) {
      const parts = [input.subarray(0, i), input.subarray(i)];
      assert.deepEqual(await parse(parts), example.rows, `${name} at byte ${i}`);
      checked++;
    }
  }
  assert.equal(checked, 1_238);
});

test('all 512 partitions of two rows preserve both the CRLF and the unterminated last line', async () => {
  const { wire, rows: expected } = truth.twoRows;
  const input = Buffer.from(wire);
  assert.equal(input.length, 10);
  // Grow all partitions by appending one byte to the last chunk or starting a new one.
  let cases = [[input.subarray(0, 1)]];
  for (let i = 1; i < input.length; i++) {
    const byte = input.subarray(i, i + 1);
    cases = cases.flatMap(a => [[...a, byte], [...a.slice(0, -1), Buffer.concat([a.at(-1), byte])]]);
  }
  assert.equal(cases.length, 512);
  for (const parts of cases) assert.deepEqual(await parse(parts), expected);
});

test('a real Node pipeline accepts Buffer and Uint8Array chunks', async () => {
  const parts = bytesOf(truth.compass.wire);
  parts[2] = Uint8Array.from(parts[2]);
  const received = [];
  await pipeline(
    Readable.from(parts),
    async function* (source) { yield* rows(source); },
    async source => { for await (const row of source) received.push(row); },
  );
  assert.deepEqual(received, truth.compass.rows);
});

test('an initial BOM is consumed once and literal U+FFFD remains legitimate content', async () => {
  const text = '\ufeff\ufeffx,\ufffd\r\n\ufeffy,z';
  assert.deepEqual(await parse(bytesOf(text)), [['\ufeffx', '\ufffd'], ['\ufeffy', 'z']]);
  assert.deepEqual(await parse(bytesOf('\ufeff')), []);
});

test('empty input, blank rows, quoted empties and trailing fields stay distinct', async () => {
  assert.deepEqual(await parse([]), []);
  assert.deepEqual(await parse(bytesOf('\r\n""\r\n,\r\nlast,')), [[], [''], ['', ''], ['last', '']]);
  assert.deepEqual(await parse(bytesOf('""')), [['']]);
});

test('this dialect rejects malformed quotes and lone record terminators at every split', async () => {
  const errors = [
    ['a"b', /quote inside/], ['"x" ', /text after/], ['"x"\t', /text after/],
    ['"open', /unterminated/], ['a,"end""', /unterminated/],
    ['a\nb', /bare LF/], ['a\rb', /expected LF/], ['a\r', /missing LF/],
    ['"line\r\none"\r\nnot"ok', /Record 2/],
  ];
  for (const [text, reason] of errors) {
    const wire = Buffer.from(text);
    for (let i = 0; i <= wire.length; i++) {
      await assert.rejects(parse([wire.subarray(0, i), wire.subarray(i)]), error =>
        error instanceof SyntaxError && reason.test(error.message));
    }
  }
});

test('incomplete terminal UTF-8 is caught at flush, invalid interior bytes fail too', async () => {
  const emoji = Buffer.from('🧭');
  for (let size = 1; size < emoji.length; size++) {
    const incomplete = emoji.subarray(0, size);
    await assert.rejects(parse([Buffer.from('start,'), incomplete, Buffer.alloc(0)]), TypeError);
  }
  for (const bytes of [[0xff], [0xe2, 0x28, 0xa1], [0xc0, 0xaf]]) {
    await assert.rejects(parse(bytes.map(byte => Buffer.of(byte))), TypeError);
  }
});

test('the record guard counts code points including syntax, resets at each row and limits quoted newlines', async () => {
  const max = n => ({ maxRecordChars: n });
  assert.deepEqual(await parse(bytesOf('🧭\r\nx\r\n'), max(3)), [['🧭'], ['x']]);
  await assert.rejects(parse(bytesOf('🧭\r\n'), max(2)), RangeError);
  await assert.rejects(parse(bytesOf('ok\r\n"1\r\n2"'), max(5)), /Record 2 exceeds/);
  await assert.rejects(parse(bytesOf(',,,,,'), max(4)), RangeError);
  for (const n of [0, -1, 1.5, '4', Infinity]) await assert.rejects(parse([], max(n)), RangeError);
});

test('string-mode inputs and accidental iteration over a single Buffer are rejected', async () => {
  await assert.rejects(parse(['x,y']), /Expected a byte chunk/);
  await assert.rejects(parse(Buffer.from('x,y')), /Expected a byte chunk/);
});

test('stopping after the first record closes the input without requesting a second chunk', async () => {
  let requests = 0;
  let closed = false;
  async function* source() {
    try {
      requests++;
      yield Buffer.from('first\r\nother\r\n');
      requests++;
      yield Buffer.from('third');
    } finally {
      closed = true;
    }
  }
  for await (const record of rows(source())) {
    assert.deepEqual(record, ['first']);
    break;
  }
  assert.equal(requests, 1);
  assert.equal(closed, true);
});

test('an upstream error propagates and discards the unfinished last row', async () => {
  const boom = new Error('synthetic read failure');
  async function* source() {
    yield Buffer.from('complete\r\npending');
    throw boom;
  }
  const output = [];
  await assert.rejects(async () => {
    for await (const row of rows(source())) output.push(row);
  }, error => error === boom);
  assert.deepEqual(output, [['complete']]);
});

test('reproduce both experiments and the error-prefix example from scratch', () => {
  const experiment = fileURLToPath(new URL('experiment.mjs', import.meta.url));
  const observed = JSON.parse(execFileSync(process.execPath, [experiment], { encoding: 'utf8' }));
  assert.deepEqual(observed, read('results.json'));
  assert.deepEqual(observed.cutAfterByteFive.streaming, truth.compass.rows);
  assert.deepEqual(observed.cutAfterByteFive.separate, [['7', '\ufffd\ufffd\ufffd,"\r\n', '']]);
  assert.deepEqual(observed.allPartitions, {
    schedules: 2 ** 15, separateWrong: 2 ** 15 - 2 ** 12,
    wrongButSameShape: 2 ** 15 - 2 ** 12, streamingWrong: 0,
  });
  assert.deepEqual(observed.blockOffsets64, {
    schedules: 64, separateWrong: 3, wrongButSameShape: 3, streamingWrong: 0,
  });
  assert.deepEqual(observed.invalidTail, {
    oneChunk: { emitted: 0, error: 'TypeError' }, twoChunks: { emitted: 1, error: 'TypeError' },
  });
});

test('diagram and runnable example use the exact same bytes as the reference', () => {
  const diagram = readFileSync(new URL('cuts.svg', import.meta.url), 'utf8');
  const octets = Array.from(diagram.matchAll(/<text x="\d+" y="155">([A-F0-9]{2})<\/text>/g), m => m[1]);
  assert.deepEqual(Buffer.from(octets.join(''), 'hex'), Buffer.from(truth.compass.wire));
  const demo = fileURLToPath(new URL('demo.mjs', import.meta.url));
  const stdout = execFileSync(process.execPath, [demo], { encoding: 'utf8' });
  assert.deepEqual(JSON.parse(stdout), truth.compass.rows[0]);
});
