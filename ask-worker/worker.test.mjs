// Run: node --test ask-worker/   (Gemini and data.json are stubbed; no key needed)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.mjs';

const env = { GEMINI_API_KEY: 'test-key', GEMINI_MODEL: 'gemini-test', DATA_BASE: 'https://example.test/ff-scout/',
  ALLOWED_ORIGINS: 'https://jaydeemm.github.io, http://localhost:8792' };
const DATA = { team: 'Alpha', week: 15, roster: [{ name: 'Tucker Kraft', flags: [{ color: 'red', reason: 'Out (knee)' }] }] };
const ask = (body, origin = 'https://jaydeemm.github.io', method = 'POST') => worker.fetch(new Request('https://w.test/', {
  method, headers: { Origin: origin, 'Content-Type': 'application/json' }, body: method === 'POST' ? JSON.stringify(body) : undefined }), env);

const GROUNDED = { candidates: [{ content: { parts: [{ text: 'Start Emmett Johnson; Kraft is out.' }] },
  groundingMetadata: { groundingChunks: [{ web: { uri: 'https://news.test/kraft', title: 'news.test' } }, { web: { uri: 'javascript:alert(1)', title: 'bad' } }],
    searchEntryPoint: { renderedContent: '<div class="chips">kraft injury</div>' } } }] };

function stub(t, gemini) {
  const calls = [];
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    if (String(url) === `${env.DATA_BASE}alpha/data.json`) return Response.json(DATA);
    if (String(url).startsWith(env.DATA_BASE)) return new Response('nope', { status: 404 });
    calls.push(JSON.parse(init.body));
    return gemini(calls.length);
  });
  return calls;
}

test('rejects other sites, non-POST, bad teams and empty or long questions', async () => {
  assert.equal((await ask({ team: 'alpha', question: 'hi' }, 'https://evil.test')).status, 403);
  assert.equal((await ask(null, 'https://jaydeemm.github.io', 'GET')).status, 405);
  assert.equal((await ask({ team: 'alpha', question: '' })).status, 400);
  assert.equal((await ask({ team: 'alpha', question: 'x'.repeat(301) })).status, 400);
  assert.equal((await ask({ team: '../secrets', question: 'hi' })).status, 400);
});

test('answers with web search on, from that team\'s data, with safe source links', async (t) => {
  const calls = stub(t, () => Response.json(GROUNDED));
  const res = await ask({ team: 'alpha', question: 'Should I start Kraft?' });
  assert.equal(res.status, 200);
  const out = await res.json();
  assert.equal(out.answer, 'Start Emmett Johnson; Kraft is out.');
  assert.deepEqual(out.sources, [{ title: 'news.test', url: 'https://news.test/kraft' }]);
  assert.equal(out.suggestions, '<div class="chips">kraft injury</div>');
  assert.deepEqual(calls[0].tools, [{ google_search: {} }]);
  assert.match(calls[0].systemInstruction.parts[0].text, /Out \(knee\)/);
  assert.equal(calls[0].contents[0].parts[0].text, 'Should I start Kraft?');
});

test('falls back to page data when web search is refused', async (t) => {
  const calls = stub(t, (n) => n === 1 ? new Response('quota', { status: 429 })
    : Response.json({ candidates: [{ content: { parts: [{ text: 'Kraft is out.' }] } }] }));
  const out = await (await ask({ team: 'alpha', question: 'Is Kraft playing?' })).json();
  assert.equal(out.answer, 'Kraft is out.');
  assert.match(out.note, /web search/i);
  assert.equal(calls[1].tools, undefined);
});

test('unknown team and used-up quota give clear messages', async (t) => {
  stub(t, () => new Response('quota', { status: 429 }));
  assert.equal((await ask({ team: 'nobody', question: 'hi' })).status, 404);
  const res = await ask({ team: 'alpha', question: 'hi' });
  assert.equal(res.status, 429);
  assert.match((await res.json()).error, /quota/);
});
