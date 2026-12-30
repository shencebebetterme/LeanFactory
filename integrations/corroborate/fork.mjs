// Local-only: mine two real successor headers over the same test burns.
// The merchant contract and the destination branch are left untouched.
import assert from "node:assert/strict"
import { readFile, writeFile } from "node:fs/promises"
import { resolve, join } from "node:path"
import { pathToFileURL } from "node:url"
import { parseArgs } from "node:util"

const { values: args } = parseArgs({
  options: { root: { type: "string", default: ".." }, out: { type: "string" } },
  strict: true, allowPositionals: false
})
assert.ok(args.out, "specify a fresh --out FILE for the observed headers")
const file = pathToFileURL(join(resolve(args.root), "lean-cctp/scripts/capture_rpc.mjs"))
const { withFixture } = await import(file)
const archived = JSON.parse(await readFile(new URL("../credit/sample/bridge/source.json", import.meta.url)))
let observations
await withFixture(async ({ source: {provider, ...source} }) => {
  assert.deepEqual(source, archived)
  const call = (method, ...params) => provider.request({method, params})
  const head = source.blocks.at(-1)
  const probe = async seconds => {
    await call("evm_mine", Number(head.timestamp) + seconds)
    const block = await call("eth_getBlockByNumber", "latest", false)
    assert.equal(Number(block.number), Number(head.number) + 1)
    assert.equal(block.parentHash, head.hash)
    assert.deepEqual(block.transactions, [])
    return block
  }
  const snap = await call("evm_snapshot")
  const primary = await probe(30)
  assert.equal(await call("evm_revert", snap), true)
  const peer = await probe(31)
  assert.notEqual(primary.hash, peer.hash)
  observations = { primary, peer }
})
assert.ok(observations)
await writeFile(args.out, JSON.stringify(observations, null, 2) + "\n", { flag: "wx", mode: 0o600 })
