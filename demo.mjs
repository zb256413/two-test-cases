import { Readable } from 'node:stream';
import { rows } from './rows.mjs';

const wire = Buffer.from('7,"🧭,""\r\n",\r\n');
const input = Readable.from([wire.subarray(0, 5), wire.subarray(5)]);

for await (const record of rows(input)) {
  console.log(JSON.stringify(record));
}
