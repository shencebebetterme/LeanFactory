// Reproduce the two local Ganache branches used by lean-reorg. Only fixed
// transactions are executed. The input contributes queries and observations.
// Validity uses block-global positions. Raw receipt differences are reported
// separately. This local replay cannot authenticate a public chain or finality.
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
import {resolve} from 'node:path'
import {text} from 'node:stream/consumers'
import {isDeepStrictEqual} from 'node:util'

assert.equal(process.argv.length, 3, 'usage: node receipt_window.mjs PROJECT_DIR')
const require = createRequire(resolve(process.argv[2], 'package.json'))
const ganache = require('ganache')
const docs = JSON.parse(await text(process.stdin))
const main = ['topic-choice', 'stale-filter', 'two-emitters', 'duplicate-slot', 'disjoint-topics', 'other-branch']
const fork = ['global-offset', 'hidden-collision']
assert.deepEqual(Object.keys(docs).sort(), [...main, ...fork].sort())

const provider = ganache.provider({
  chain: {chainId: 31337, time: new Date('2025-01-01T00:00:00Z')},
  miner: {timestampIncrement: 1}, wallet: {deterministic: true}, logging: {quiet: true}
})
const rpc = (method, ...params) => provider.request({method, params})
const mine = () => rpc('evm_mine')
const qty = n => '0x' + n.toString(16)
const word = n => '0x' + n.toString(16).padStart(64, '0')
const result = {}

async function compare(tag) {
  const {chainId, query, blocks, observed} = docs[tag]
  assert.equal(chainId, await rpc('eth_chainId'))
  assert.equal(blocks.length, Number(query.toBlock) - Number(query.fromBlock) + 1)
  let rawIndexDifferences = 0
  let globalIndexDifferences = 0
  for (const [i, block] of blocks.entries()) {
    const height = qty(Number(query.fromBlock) + i)
    const {number, hash, parentHash, transactions} = await rpc('eth_getBlockByNumber', height, false)
    const {receipts, ...header} = block
    assert.deepEqual(header, {number, hash, parentHash, transactions})
    assert.equal(receipts.length, transactions.length)
    const all = await rpc('eth_getLogs', {fromBlock: height, toBlock: height})
    let position = 0
    for (const [j, tx] of transactions.entries()) {
      const {blockNumber, blockHash, transactionHash, transactionIndex, status, logs} =
        await rpc('eth_getTransactionReceipt', tx)
      const {logs: supplied, ...info} = receipts[j]
      assert.deepEqual(info, {blockNumber, blockHash, transactionHash, transactionIndex, status})
      assert.equal(supplied.length, logs.length)
      for (const [k, log] of logs.entries()) {
        // Ganache can restart receipt indices in the next transaction. Its
        // unfiltered range scan independently exposes the block-global index.
        const global = all[position]
        assert.equal(global.logIndex, qty(position))
        position++
        assert.match(supplied[k].logIndex, /^0x(0|[1-9a-f][0-9a-f]*)$/)
        assert.deepEqual({...log, logIndex: global.logIndex}, global)
        assert.deepEqual({...supplied[k], logIndex: log.logIndex}, log)
        rawIndexDifferences += Number(supplied[k].logIndex !== log.logIndex)
        globalIndexDifferences += Number(supplied[k].logIndex !== global.logIndex)
      }
    }
    assert.equal(position, all.length)
  }
  const scan = await rpc('eth_getLogs', query)
  const scanEqual = isDeepStrictEqual(scan, observed)
  result[tag] = {valid: scanEqual && globalIndexDifferences === 0, matched: scan.length,
    observed: observed.length, scanEqual, rawIndexDifferences, globalIndexDifferences}
}

try {
  const [from] = await rpc('eth_accounts')
  const send = tx => rpc('eth_sendTransaction', {from, gasPrice: '0x77359400', gas: '0x40000', ...tx})
  async function deploy(code) {
    const n = (code.length / 2).toString(16).padStart(2, '0')
    const data = '0x60' + n + '600c60003960' + n + '6000f3' + code
    const r = await rpc('eth_getTransactionReceipt', await send({data}))
    assert.equal(r.status, '0x1')
    return r.contractAddress
  }
  // Three LOG3 events carrying one calldata word, plus a separate revert contract.
  const emitter = '6020600060003760ee6055601160206000a360ff6055601160206000a360ee6066602260206000a300'
  const a = await deploy(emitter)
  const b = await deploy(emitter)
  const fail = await deploy('60006000fd')
  await mine()
  await rpc('miner_stop')
  const snapshot = await rpc('evm_snapshot')
  const tx = await send({to: a, data: word(1)})
  await send({to: fail})
  await mine()
  await send({to: b, data: word(5)})
  await mine()
  await send({to: a, data: word(3)})
  await mine()
  for (const tag of main) await compare(tag)
  const firstLog = async () => (await rpc('eth_getLogs', {fromBlock: '0x5', toBlock: '0x5'}))[0]
  const original = await firstLog()

  assert(await rpc('evm_revert', snapshot))
  assert.equal(await send({to: a, data: word(1)}), tx)
  await send({to: b, data: word(5)})
  await mine()
  for (const tag of fork) await compare(tag)
  const alternate = await firstLog()
  assert.notEqual(original.blockHash, alternate.blockHash)
  assert.deepEqual({...original, blockHash: alternate.blockHash}, alternate)
  assert.deepEqual(docs['other-branch'].observed[0], alternate)
} finally {
  await provider.disconnect()
}
console.log(JSON.stringify(result))
