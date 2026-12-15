import test from 'node:test';
import assert from 'node:assert/strict';
import {gate} from '../scripts/gate.mjs';

const sha = 'a'.repeat(40);
const env = {VERCEL_ENV:'production', VERCEL_GIT_COMMIT_REF:'main', VERCEL_GIT_COMMIT_SHA:sha};
const run = {head_sha:sha, head_branch:'main', event:'push', status:'completed', conclusion:'success'};
const reply = item => async () => Response.json({workflow_runs:[item]});
const tick = async () => {};
test('accept successful main push', () => gate(env,reply(run),tick));
test('reject failed or cancelled gate', async () => {
  for (const conclusion of ['failure','cancelled','skipped'])
    await assert.rejects(gate(env,reply({...run,conclusion}),tick), /Quality Gate/);
});
test('reject unrelated or pending checks', async () => {
  for (const change of [{head_sha:'b'.repeat(40)},{event:'pull_request'},{status:'queued'}])
    await assert.rejects(gate(env,reply({...run,...change}),tick), /timeout/);
});
test('fail closed without metadata or API', async () => {
  await assert.rejects(gate({},reply(run),tick), /Missing/);
  await assert.rejects(gate(env,async()=>({ok:false,status:403}),tick), /403/);
});
