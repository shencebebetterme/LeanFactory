// Private exercise only. Expose the pinned CCTP fixture through loopback reads.
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { createServer } from 'node:http';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [root, kind] = process.argv.slice(2);
assert.ok(root && ['hook', 'plain'].includes(kind));
const { withFixture } = await import(pathToFileURL(resolve(root, 'lean-cctp/scripts/capture_rpc.mjs')));
const methods = new Set(['eth_chainId', 'eth_getBlockByNumber', 'eth_getTransactionReceipt',
                         'eth_getTransactionByHash', 'eth_call']);

async function open(provider) {
  const used = new Set();
  const server = createServer(async (req, res) => {
    try {
      assert.equal(req.method, 'POST');
      assert.equal(req.url, '/');
      assert.ok(Number(req.headers['content-length']) <= 1024);
      let raw = '';
      for await (const chunk of req) raw += chunk;
      const { id, params, method, jsonrpc } = JSON.parse(raw);
      assert.equal(jsonrpc, '2.0');
      assert.ok(methods.has(method));
      if (method === 'eth_call') assert.match(params[0].data, /^0x(313ce567|70a082310{24}[a-f0-9]{40})$/);
      const result = await provider.request({ method, params });
      used.add(method);
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ id, jsonrpc, result }));
    } catch {
      res.writeHead(400).end();
    }
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  return { server, used, url: 'http://127.0.0.1:' + server.address().port };
}

await withFixture(async ({ source, destination }) => {
  const endpoints = [];
  try {
    for (const branch of [source, destination]) endpoints.push(await open(branch.provider));
    process.stdout.write(JSON.stringify(endpoints.map(e => e.url)) + '\n');
    process.stdin.resume();
    await once(process.stdin, 'end');
    for (const { used } of endpoints) assert.deepEqual(used, methods);
  } finally {
    for (const { server } of endpoints) server.close();
  }
}, { plain: kind === 'plain' });
