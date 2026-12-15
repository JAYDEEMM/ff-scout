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

// Tavily web search: only for news-type questions, and only when a key is set.
const TAVILY = 'https://api.tavily.com/search';
const NEWS = { results: [{ title: 'Kraft ruled out', url: 'https://news.test/kraft', content: 'Packers TE Tucker Kraft ruled out Sunday.' },
  { title: 'bad', url: 'javascript:alert(1)', content: 'x' }] };
function stubWeb(t, tavily) {
  const seen = { gemini: [], tavily: [] };
  t.mock.method(globalThis, 'fetch', async (url, init) => {
    if (String(url) === `${env.DATA_BASE}alpha/data.json`) return Response.json(DATA);
    if (String(url) === TAVILY) { seen.tavily.push({ body: JSON.parse(init.body), auth: init.headers.Authorization }); return tavily(); }
    seen.gemini.push(JSON.parse(init.body));
    return Response.json(ANSWER);
  });
  return seen;
}
const askWeb = (question) => worker.fetch(new Request('https://w.test/', { method: 'POST',
  headers: { Origin: 'https://jaydeemm.github.io', 'Content-Type': 'application/json' },
  body: JSON.stringify({ team: 'alpha', question }) }), { ...env, TAVILY_API_KEY: 'tvly-test' });

test('news questions search Tavily and pass the results and safe links along', async (t) => {
  const seen = stubWeb(t, () => Response.json(NEWS));
  const out = await (await askWeb('Is Tucker Kraft playing this week?')).json();
  assert.equal(seen.tavily.length, 1);
  assert.equal(seen.tavily[0].auth, 'Bearer tvly-test');
  assert.match(seen.tavily[0].body.query, /Tucker Kraft/);
  assert.match(seen.gemini[0].systemInstruction.parts[0].text, /ruled out Sunday/);
  assert.deepEqual(out.sources, [{ title: 'Kraft ruled out', url: 'https://news.test/kraft' }]);
  assert.equal(out.answer, 'Start Emmett Johnson; Kraft is out.');
});

test('lineup questions skip the search to save the free allowance', async (t) => {
  const seen = stubWeb(t, () => Response.json(NEWS));
  const out = await (await askWeb('Who should I start at flex?')).json();
  assert.equal(seen.tavily.length, 0);
  assert.equal(out.sources, undefined);
});

test('a failed search still answers from the page data', async (t) => {
  const seen = stubWeb(t, () => new Response('limit', { status: 432 }));
  const out = await (await askWeb('Any injury news on Kraft?')).json();
  assert.equal(out.answer, 'Start Emmett Johnson; Kraft is out.');
  assert.match(out.note, /web search/i);
  assert.equal(seen.gemini.length, 1);
});

test('no Tavily key means no search', async (t) => {
  const seen = stubWeb(t, () => Response.json(NEWS));
  await ask({ team: 'alpha', question: 'Is Kraft playing?' });
  assert.equal(seen.tavily.length, 0);
});
