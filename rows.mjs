// A deliberately narrow CSV reader. See README.md for the exact dialect.

async function* decode(chunks) {
  const utf8 = new TextDecoder('utf-8', { fatal: true });
  for await (const chunk of chunks) {
    if (!(chunk instanceof Uint8Array)) throw new TypeError('Expected a byte chunk');
    yield utf8.decode(chunk, { stream: true });
  }
  yield utf8.decode(); // A truncated final character must fail here.
}

export function rows(chunks, options) {
  return parseText(decode(chunks), options);
}

// Also exported so the experiment can replace only the decoding step.
export async function* parseText(parts, { maxRecordChars = 65_536 } = {}) {
  if (!Number.isSafeInteger(maxRecordChars) || maxRecordChars < 1) {
    throw new RangeError('maxRecordChars must be a positive safe integer');
  }
  let state = 'start';
  let cells = [];
  let field = '';
  let number = 1;
  let length = 0;

  function fail(reason) {
    throw new SyntaxError(`Record ${number} – ${reason}`);
  }

  for await (const part of parts) {
    for (const ch of part) {
      // Count code points, including CSV punctuation and the terminating CRLF.
      if (++length > maxRecordChars) {
        throw new RangeError(`Record ${number} exceeds maxRecordChars`);
      }

      if (state === 'cr') {
        if (ch !== '\n') fail('expected LF after CR');
        yield cells;
        cells = [];
        length = 0;
        number++;
        state = 'start';
        continue;
      }

      if (state === 'quoted') {
        if (ch === '"') state = 'afterQuote';
        else field += ch; // Commas, CR and LF are literal inside quotes.
        continue;
      }

      if (state === 'afterQuote' && ch === '"') {
        field += '"';
        state = 'quoted';
        continue;
      }

      if (ch === ',' || ch === '\r') {
        // A completely blank record produces [], while "" produces [''].
        if (ch !== '\r' || length !== 1) cells.push(field);
        field = '';
        state = ch === ',' ? 'start' : 'cr';
        continue;
      }

      if (ch === '\n') fail('unexpected bare LF');
      if (state === 'afterQuote') fail('text after closing quote');
      if (ch === '"') {
        if (state !== 'start') fail('quote inside an unquoted field');
        state = 'quoted';
      } else {
        field += ch;
        state = 'bare';
      }
    }
  }

  if (state === 'cr') fail('missing LF at end of input');
  if (state === 'quoted') fail('unterminated quoted field');
  if (length) {
    cells.push(field);
    yield cells;
  }
}
