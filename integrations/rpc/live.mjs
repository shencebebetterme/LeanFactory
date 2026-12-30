// Exercise the production HTTP reader against two freshly mined local chains.
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { once } from 'node:events';
import { cp, copyFile, readFile, mkdtemp, mkdir, rm } from 'node:fs/promises';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { resolve, join } from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';
import { promisify, parseArgs } from 'node:util';

const { values: args } = parseArgs({options: {
  root: {type: 'string', default: '..'}, out: {type: 'string'}, case: {type: 'string'},
  plain: {type: 'boolean', default: false}, review: {type: 'boolean', default: false}
}});
assert.ok(args.out, 'Use --out NEW_DIR [--case DIR] [--root WORKSPACE] [--plain] [--review]');
const hub = fileURLToPath(new URL('../../', import.meta.url));
const input = resolve(args.case ?? join(hub, 'integrations/credit', args.plain ? 'sample-iris' : 'sample'));
const root = resolve(args.root);
const out = resolve(args.out);
const {withFixture} = await import(pathToFileURL(join(root, 'lean-cctp/scripts/capture_rpc.mjs')));
const read = async path => JSON.parse(await readFile(path, 'utf8'));
const run = (argv, env = {}) => promisify(execFile)('python3', ['-BS', '-m', ...argv], {
  env: {...process.env, ...env}, cwd: hub, timeout: 240000, maxBuffer: 4 << 20
});
const permitted = new Set(['eth_chainId', 'eth_getBlockByNumber', 'eth_getTransactionByHash',
                           'eth_getTransactionReceipt', 'eth_call']);
const actions = new Map();


async function open(provider) {
  const server = createServer(async (request, response) => {
    try {
      assert.equal(request.method, 'POST');
      assert.equal(request.url, '/');
      assert.ok(Number(request.headers['content-length']) <= 1024);
      let body = '';
      for await (const chunk of request) body += chunk;
      const {method, params, id, jsonrpc} = JSON.parse(body);
      assert.equal(jsonrpc, '2.0');
      assert.ok(permitted.has(method));
      if (method === 'eth_call') assert.match(params[0].data, /^0x(313ce567|70a082310{24}[0-9a-f]{40})$/);
      actions.set(method, (actions.get(method) ?? 0) + 1);
      const result = await provider.request({method, params});
      response.writeHead(200, {'Content-Type': 'application/json'});
      response.end(JSON.stringify({id, jsonrpc, result}));
    } catch {
      response.writeHead(400).end();
    }
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  return {server, url: 'http://127.0.0.1:' + server.address().port};
}


const tmp = await mkdtemp(join(tmpdir(), 'lf-rpc-'));
const plan = join(tmp, 'request');
const books = join(tmp, 'books');
const plainCase = join(tmp, 'direct');
try {
  for (const name of ['merchant', 'bridge']) {
    await cp(join(input, name), join(plainCase, name), {recursive: true});
  }
  await run(['integrations.rpc', 'plan', plainCase, '--out', plan]);
  if (args.review) {
    for (const dir of ['merchant', 'bridge']) await mkdir(join(books, dir), {recursive: true});
    for (const name of ['bridge/journal.json','merchant/journal.csv','merchant/balances.csv','merchant/policy.json']) {
      await copyFile(join(input, name), join(books, name));
    }
  }
  await withFixture(async ({source, destination, journal, deployment}) => {
    assert.deepEqual(deployment, await read(join(input, 'bridge/deployment.json')));
    assert.deepEqual(journal, await read(join(input, 'bridge/journal.json')));
    const opened = [];
    try {
      for (const branch of [source, destination]) opened.push(await open(branch.provider));
      const route = args.plain ? ['--iris', join(input, 'iris')] : ['--deployment', join(plan, 'bridge/deployment.json')];
      const task = args.review ? ['integrations.rpc.reconcile', '--root', root, '--books', books, ...route,
          '--transactions', join(plan, 'transactions.json')] : ['integrations.rpc', 'capture', plan];
      await run([...task, '--live', '--out', out], {LF_SOURCE_RPC: opened[0].url, LF_DESTINATION_RPC: opened[1].url});
      const target = args.review ? join(out, 'inputs/credit') : out;
      for (const [side, {provider, ...branch}] of Object.entries({source, destination})) {
        assert.deepEqual(await read(join(target, 'bridge', side + '.json')), branch);
      }
    } finally {
      for (const {server} of opened) server.close();
    }
  }, {plain: args.plain});
  assert.deepEqual(new Set(actions.keys()), permitted);
  if (!args.review) {
    await run(['integrations.credit.run', '--input', out, '--out', join(tmp, 'checked'), '--root', root]);
  }
  const report = await read(args.review ? join(out, 'review/cases/credit/result.json') : join(tmp, 'checked/result.json'));
  assert.equal(report.status, 'accepted');
  if (args.review) {
    const gate = await read(join(out, 'review/report.json'));
    assert.ok(gate.gate.leanchecker && gate.status === 'accepted');
    if (args.plain) assert.equal(report.details.local.iris.status, 'accepted');
  }
  console.log(JSON.stringify({reads: Object.fromEntries(actions), result: report.summary}));
} finally {
  await rm(tmp, {recursive:true, force:true});
}
