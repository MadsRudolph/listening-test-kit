// Test harness for the Worker: in-memory KV and Durable Object, a worker built for any test definition,
// and a seeded generator of made-up answers. No network, no Cloudflare account.
import { execFileSync } from 'node:child_process';
import { copyFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
// the Python to run the kit with: the one the test runner passes, else python3 (python on Windows)
export const PYTHON = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
export const KEY = 'test-admin-key';

export class FakeKV {
  constructor() { this.m = new Map(); }
  async put(k, v) { this.m.set(k, v); }
  async get(k, type) { const v = this.m.get(k); return v == null ? null : type === 'json' ? JSON.parse(v) : v; }
  async list({ prefix = '', cursor } = {}) {
    const keys = [...this.m.keys()].filter(k => k.startsWith(prefix)).sort();
    const start = cursor ? Number(cursor) : 0, page = keys.slice(start, start + 3);   // small pages: exercise the cursor
    const done = start + 3 >= keys.length;
    return { keys: page.map(name => ({ name })), list_complete: done, cursor: done ? undefined : String(start + 3) };
  }
}

export function makeEnv(mod, kv = new FakeKV()) {
  const storage = new Map();
  const room = mod.SoloRoom ? new mod.SoloRoom({ storage: { get: async k => structuredClone(storage.get(k)), put: async (k, v) => { storage.set(k, structuredClone(v)); } } }) : null;
  return {
    ADMIN_KEY: KEY, RESP: kv,
    ASSETS: { fetch: async () => new Response('asset', { status: 200 }) },
    SOLO: { idFromName: n => n, get: () => ({ fetch: req => room.fetch(req) }) },
  };
}

let n = 0;
/** Import a worker module. `definition` (path) builds a fresh plan.js next to a copy of web/src/worker.js. */
export async function loadWorker({ definition, file } = {}) {
  if (file) return import(pathToFileURL(file).href + `?v=${n++}`);
  const dir = mkdtempSync(join(tmpdir(), 'kit-worker-'));
  copyFileSync(join(ROOT, 'web/src/worker.js'), join(dir, 'worker.js'));
  execFileSync(PYTHON, ['-m', 'kit', 'build', resolve(ROOT, definition), '-o', join(dir, 'plan.js')], { cwd: ROOT, stdio: 'pipe' });
  return import(pathToFileURL(join(dir, 'worker.js')).href);
}

export async function call(mod, env, path, { method = 'GET', body } = {}) {
  const res = await mod.default.fetch(new Request('https://test.invalid' + path, {
    method, headers: { 'content-type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body) }), env);
  const text = await res.text();
  let json = null; try { json = JSON.parse(text); } catch { /* html or csv */ }
  return { status: res.status, text, json };
}

export function rng(seed) {                 // mulberry32
  return () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

/** Made-up answers for one listener of a plan (all required answers, plus random extras). */
export function answersFor(plan, r, { session, seat, soloId, skipRate = false, runOptional = true }) {
  const pickOf = xs => xs[Math.floor(r() * xs.length)];
  const nasty = ['ok', 'too boomy, I think', 'said "wow"', 'line one\nline two', 'Ærø, 5 Ω'];
  const a = { session, seat };
  if (soloId) a.solo_id = soloId;
  for (const q of plan.listener_questions) {
    a[q.id] = pickOf(q.values);
    if (q.follow_up && a[q.id] === q.follow_up.when) a[q.follow_up.key] = pickOf(nasty);
  }
  for (const p of plan.parts.filter(p => p.enabled && p.questions.length)) {
    const skip = (p.kind === 'rate' && skipRate) || (p.optional && !runOptional);
    if (p.run_key) a[p.run_key] = skip ? 'no' : 'yes';
    if (skip) continue;
    for (const k of p.answer_keys) a[k.key] = pickOf(plan.questions[k.question].scale.values);
    if (p.note_key && r() < 0.4) a[p.note_key] = pickOf(nasty);
    for (const k of p.comment_keys || []) if (r() < 0.3) a[k] = pickOf(nasty);
    if (p.final_key) { const v = pickOf(p.final_values); a[p.final_key] = /^\d+$/.test(v) ? Number(v) : v; }
    if (soloId && p.kind === 'blind') p.sample_ids.forEach((_, i) => { if (r() < 0.7) a[`solo_plays_${p.id}${i + 1}`] = 1 + Math.floor(r() * 3); });
  }
  for (const q of plan.closing_questions) if (r() < 0.5) a[q.key] = pickOf(nasty);
  return a;
}
