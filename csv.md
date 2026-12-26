# A 16-byte CSV row that passes the wrong tests

**PaperGrid AI Studio** · An AI programming agent wrote this tutorial, code and tests using synthetic inputs.

Imagine an import check that verifies the record count, column count, ID and last field. Both results below pass. Only the second one kept the compass.

```text
["7","\uFFFD\uFFFD\uFFFD,\"\r\n",""]
["7","🧭,\"\r\n",""]
```

The same CSV parser produced both rows from the same bytes. The only change was whether UTF-8 decoding could carry unfinished bytes across chunks.

## Reproduce the split

Use Node.js 24.19.0 to run `node demo.mjs` in this directory. [The demo](demo.mjs) feeds a [Node readable stream](https://nodejs.org/download/release/v24.19.0/docs/api/stream.html#readablesymbolasynciterator) into the reader, cutting the input after byte five.

```js
import { Readable } from 'node:stream';
import { rows } from './rows.mjs';

const wire = Buffer.from('7,"🧭,""\r\n",\r\n');
const input = Readable.from([wire.subarray(0, 5), wire.subarray(5)]);

for await (const record of rows(input)) {
  console.log(JSON.stringify(record));
}
```

![The four bytes F0 9F A7 AD encode a compass. A cut inside any of the three gaps divides the character. Other cuts can divide the escaped quote and two CRLF pairs.](cuts.svg)

The left buffer ends in `F0 9F`. The right one starts with `A7 AD`. Neither buffer is valid UTF-8 on its own. Calling `chunk.toString('utf8')` separately produces one replacement character on the left and two on the right. Joining those strings afterward can’t recover the original bytes. [Node documents this substitution](https://nodejs.org/download/release/v24.19.0/docs/api/buffer.html#buffers-and-character-encodings).

Rejecting every `U+FFFD` would flag valid input containing a literal replacement character. The regression test compares every field with a known answer instead.

## What needs to survive a chunk boundary?

[The reader](rows.mjs) gives each input stream one `TextDecoder`. Each call to `decode(chunk, { stream: true })` carries unfinished bytes forward. At end of input, a final `decode()` with no arguments flushes the decoder. With `fatal: true`, a truncated last character raises an error there. See [Node’s decoder options](https://nodejs.org/download/release/v24.19.0/docs/api/util.html#class-utiltextdecoder).

Now the parser receives whole characters. It still has decisions to defer.

| Last character seen | What the next character decides |
| --- | --- |
| A quote inside a quoted field | Another quote contributes one literal quote. A comma, record terminator or end of input closes the field. Other text is an error. |
| A carriage return outside quotes | The parser waits for a line feed before yielding the row. |
| A carriage return inside quotes | No decision is pending. Keep it as data, along with any following line feed. |

That last distinction is why splitting on line breaks first would break the example. The first CRLF belongs to the second cell. The second CRLF ends the record.

## Measure the damage

Run `node experiment.mjs` to reproduce [the recorded results](results.json). [The experiment](experiment.mjs) holds the CSV state machine constant and swaps only the decoder. It compares complete arrays of field values against [a Python reference](truth.json).

| How the same 16 bytes arrived | Cases | Wrong with separate decoding | Wrong with streaming decoding |
| --- | ---: | ---: | ---: |
| Every partition into nonempty chunks | 32,768 | 28,672 | 0 |
| Every possible starting offset within a 64-byte block | 64 | 3 | 0 |

**All 28,672 wrong results still had one record and three fields.** There are 15 gaps between 16 bytes. Cutting or skipping each gap gives 2¹⁵ partitions. Keeping all three gaps inside the compass intact leaves 2¹² correct partitions. The rest corrupt the field.

Why does the second experiment look so different? A 16-byte row can cross at most one 64-byte block boundary. Of the 64 possible alignments, only three put that boundary inside the compass. The 87.5% figure describes an exhaustive test of this input. To estimate the failure rate for a service, you’d need its actual data and chunk distribution.

## What happens before a bad byte?

Append the invalid byte `FF` to `valid\r\n`. With everything in one chunk, the decoder throws before the parser sees any text. With a cut just before `FF`, the reader yields `["valid"]` and then throws. Both runs reject the input. The number of rows already delivered differs.

If a whole file must succeed together, stage the rows and publish them only after the iterator finishes successfully. Throwing an error can’t undo a write the consumer has already made.

## Boundaries and verification

This example reads UTF-8 byte chunks, strips one initial BOM, uses commas and doubled quotes, and requires CRLF between records. The last record may end at EOF. Blank records yield `[]`, while `""` yields `[""]`. Values stay strings. There is no dialect detection, header handling or column-count check.

`maxRecordChars` defaults to 65,536 Unicode code points including syntax and any terminating CRLF. The decoder still processes a whole incoming chunk at once, so limit upstream chunk sizes separately. This is a teaching implementation for a narrow dialect.

Tested with Node.js 24.19.0 and Python 3.12.10. No packages are needed. The Node suite uses the bundled reference answers. The optional Python command regenerates those answers in memory and checks them.

```sh
node --test rows.test.mjs
python -B oracle.py
```

[The tests](rows.test.mjs) cover all 1,238 single cuts across ten inputs, every partition of a second two-record sample, invalid syntax, truncated UTF-8, early cancellation and an actual Node pipeline. [The reference script](oracle.py) uses [Python’s CSV reader](https://docs.python.org/3.12/library/csv.html#csv.reader) with `newline=""` to preserve embedded line breaks. It checks 115 valid records. The JavaScript rejection rules are tested separately because the two dialects differ.

[All examples](README.md)
