// Run: node --test ask-worker/   (Gemini and data.json are stubbed; no key needed)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import worker from './worker.mjs';

const env = { GEMINI_API_KEY: 'test-key', GEMINI_MODEL: 'gemini-test', DATA_BASE: 'https://example.test/ff-scout/',
  ALLOWED_ORIGINS: 'https://jaydeemm.github.io, http://localhost:8792' };
const DATA = { team: 'Alpha', week: 15, roster: [{ name: 'Tucker Kraft', flags: [{ color: 'red', reason: 'Out (knee)' }] }] };
const ask = (body, origin = 'https://jaydeemm.github.io', method = 'POST') => worker.fetch(new Request('https://w.test/', {
  method, headers: { Origin: origin, 'Content-Type': 'application/json' }, body: method === 'POST' ? JSON.stringify(body) : undefined }), env);

const ANSWER = { candidates: [{ content: { parts: [{ text: 'Start Emmett Johnson; Kraft is out.' }] } }] };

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

test('answers from that team\'s data with one call and no web search', async (t) => {
  const calls = stub(t, () => Response.json(ANSWER));
  const res = await ask({ team: 'alpha', question: 'Should I start Kraft?' });
  assert.equal(res.status, 200);
  assert.deepEqual(await res.json(), { answer: 'Start Emmett Johnson; Kraft is out.' });
  assert.equal(calls.length, 1);
  assert.equal(calls[0].tools, undefined);
  assert.match(calls[0].systemInstruction.parts[0].text, /Out \(knee\)/);
  assert.doesNotMatch(calls[0].systemInstruction.parts[0].text, /Google Search/);
  assert.equal(calls[0].contents[0].parts[0].text, 'Should I start Kraft?');
});

test('unknown team and used-up quota give clear messages', async (t) => {
  stub(t, () => new Response('quota', { status: 429 }));
  assert.equal((await ask({ team: 'nobody', question: 'hi' })).status, 404);
  const res = await ask({ team: 'alpha', question: 'hi' });
  assert.equal(res.status, 429);
  assert.match((await res.json()).error, /quota/);
});
