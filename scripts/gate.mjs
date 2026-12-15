export async function gate(env, request = fetch, wait = ms => new Promise(resolve => setTimeout(resolve, ms))) {
  if (env.VERCEL_ENV === 'preview') return;
  const sha = env.VERCEL_GIT_COMMIT_SHA;
  if (env.VERCEL_ENV !== 'production' || env.VERCEL_GIT_COMMIT_REF !== 'main' || !/^[0-9a-f]{40}$/.test(sha))
    throw Error('Missing production main commit');
  const url = 'https://api.github.com/repos/rado8888/deps-sofia-master/actions/workflows/quality.yml/runs'
    + '?branch=main&event=push&head_sha=' + sha;
  for (let attempt = 0; attempt < 24; attempt++) {
    const response = await request(url, {signal: AbortSignal.timeout(10000)});
    if (!response.ok) throw Error('GitHub Actions unavailable: ' + response.status);
    const run = (await response.json()).workflow_runs.find(r =>
      r.head_sha === sha && r.head_branch === 'main' && r.event === 'push');
    if (run?.status === 'completed') {
      if (run.conclusion !== 'success') throw Error('Quality Gate: ' + run.conclusion);
      return;
    }
    await wait(20000);
  }
  throw Error('Quality Gate timeout');
}
