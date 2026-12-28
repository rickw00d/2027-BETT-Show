const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require.resolve('../static/common.js'), 'utf8');
function send(fetch, onEvent = () => {}, timer = setTimeout) {
  const edge = vm.runInNewContext(source + '\nEdge', {
    fetch, AbortController, TextDecoder, setTimeout: timer, clearTimeout,
  });
  return edge.streamPost('/api/tutor', {}, onEvent);
}
const stream = text => async () => new Response(text, {
  headers: { 'Content-Type': 'text/event-stream; charset=utf-8' },
});
const token = 'event: token\ndata: {"text":"four"}\n\n';
test('delivers a complete reply once', async () => {
  const seen = [];
  await send(stream(token + 'event: done\ndata: {}\n\n'), name => seen.push(name));
  assert.deepEqual(seen, ['token', 'done']);
});
test('incomplete answers trigger the retry path', async () => {
  await assert.rejects(send(stream(token)), /ended early/);
});
test('a captive portal is not a tutor response', async () => {
  await assert.rejects(send(async () => new Response('<html>')), /unavailable/);
});
test('model errors do not enter the chat history', async () => {
  await assert.rejects(send(stream('event: error\ndata: {"message":"Busy"}\n\n')), /Busy/);
});
test('a stalled connection can be retried', async () => {
  const stalled = (_, { signal }) => new Promise((resolve, reject) => {
    signal.addEventListener('abort', () => reject(signal.reason));
  });
  await assert.rejects(send(stalled, undefined, fn => setTimeout(fn, 1)), {name:'AbortError'});
});
