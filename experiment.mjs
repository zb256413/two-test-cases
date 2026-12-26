// Run with "node experiment.mjs". No files or network calls are required beyond this kit.
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { isDeepStrictEqual } from 'node:util';
import { rows, parseText } from './rows.mjs';

const { compass } = JSON.parse(readFileSync(new URL('truth.json', import.meta.url), 'utf8'));
const wire = Buffer.from(compass.wire);
const expected = compass.rows;
assert.equal(wire.length, 16);

// Hold the CSV parser constant. Only the conversion of bytes to text changes.
const separate = chunks => Array.fromAsync(parseText(chunks.map(b => b.toString('utf8'))));
const streaming = chunks => Array.fromAsync(rows(chunks));

function* partitions() {
  // One bit per internal byte boundary. This enumeration is for this tiny input only.
  for (let mask = 0; mask < 2 ** (wire.length - 1); mask++) {
    const parts = [];
    let start = 0;
    for (let end = 1; end < wire.length; end++) {
      if (mask & (1 << (end - 1))) {
        parts.push(wire.subarray(start, end));
        start = end;
      }
    }
    parts.push(wire.subarray(start));
    yield parts;
  }
}

function* alignments() {
  // Imagine the first byte at each possible offset inside a 64-byte block.
  // Only the bytes of this one row are supplied to the parser.
  for (let offset = 0; offset < 64; offset++) {
    const remaining = 64 - offset;
    if (remaining >= wire.length) yield [wire];
    else yield [wire.subarray(0, remaining), wire.subarray(remaining)];
  }
}

async function count(schedules) {
  const tally = { schedules: 0, separateWrong: 0, wrongButSameShape: 0, streamingWrong: 0 };
  for (const parts of schedules) {
    assert.deepEqual(Buffer.concat(parts), wire);
    tally.schedules++;
    const bad = await separate(parts);
    const good = await streaming(parts);
    if (!isDeepStrictEqual(bad, expected)) {
      tally.separateWrong++;
      if (bad.length === 1 && bad[0].length === 3) tally.wrongButSameShape++;
    }
    if (!isDeepStrictEqual(good, expected)) tally.streamingWrong++;
  }
  return tally;
}

async function beforeError(chunks) {
  let emitted = 0;
  try {
    for await (const row of rows(chunks)) {
      assert.deepEqual(row, ['valid']);
      emitted++;
    }
  } catch (error) {
    assert.ok(error instanceof TypeError);
    return { emitted, error: error.name };
  }
  throw new Error('Expected invalid UTF-8 to be rejected');
}

const split = [wire.subarray(0, 5), wire.subarray(5)];
const valid = Buffer.from('valid\r\n');
const invalid = Buffer.from([0xff]);
const report = {
  bytes: wire.length,
  cutAfterByteFive: { separate: await separate(split), streaming: await streaming(split) },
  allPartitions: await count(partitions()),
  blockOffsets64: await count(alignments()),
  invalidTail: {
    oneChunk: await beforeError([Buffer.concat([valid, invalid])]),
    twoChunks: await beforeError([valid, invalid]),
  },
};
const output = JSON.stringify(report, null, 2).replaceAll('\ufffd', '\\uFFFD') + '\n';
if (process.argv.includes('--write')) {
  writeFileSync(new URL('results.json', import.meta.url), output);
}
process.stdout.write(output);
