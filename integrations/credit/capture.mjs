// Optional capture only. All transactions originate in the sibling's synthetic
// Ganache exercise. Nothing is read from the evidence directory or a network.
import assert from 'node:assert/strict'
import { mkdirSync, writeFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

// The Python driver sets cwd to the trusted lean-cctp repository.
const require = createRequire(join(process.cwd(), 'package.json'))
const { Interface, toQuantity } = require('ethers')
const ganache = require('ganache')
const { withFixture } = await import(pathToFileURL(join(process.cwd(), 'scripts/capture_rpc.mjs')))

const abi = new Interface([
  'function decimals() view returns (uint8)',
  'function balanceOf(address) view returns (uint256)',
  'function approve(address,uint256)',
])

async function observations(rpc, original, anchorHeight) {
  const header = n => rpc('eth_getBlockByNumber', toQuantity(n), false)
  const chainId = await rpc('eth_chainId')
  const anchor = await header(anchorHeight)
  const token = original.decimals.token
  const accounts = [...new Set(original.balances.map(b => b.account))]
  const raw = (block, name, ...args) =>
    rpc('eth_call', { to: token, data: abi.encodeFunctionData(name, args) }, block.number)
  const decimals = { token, blockHash: anchor.hash, result: await raw(anchor, 'decimals') }
  const blocks = [], receipts = [], transactions = [], balances = []
  const tip = Number(await rpc('eth_blockNumber'))
  for (let n = anchorHeight; n <= tip; n++) {
    const h = await header(n)
    for (const account of accounts) {
      balances.push({ blockNumber: h.number, blockHash: h.hash, token, account,
        result: await raw(h, 'balanceOf', account) })
    }
    if (n === anchorHeight) continue
    blocks.push(h)
    for (const hash of h.transactions) {
      transactions.push(await rpc('eth_getTransactionByHash', hash))
      receipts.push(await rpc('eth_getTransactionReceipt', hash))
    }
  }
  return { chainId, anchor, blocks, receipts, transactions, decimals, balances }
}

// Ganache 7.9.2 reports receipt-local ordinals from eth_getTransactionReceipt.
// Independently ask for every block log. Preserve both observations and
// require equality in all other fields before constructing a test view.
async function busyViews(rpc, direct, start) {
  const events = await rpc('eth_getLogs', { fromBlock: toQuantity(start + 1), toBlock: 'latest' })
  const entire = structuredClone(direct)
  let cursor = 0
  for (const receipt of entire.receipts) {
    receipt.logs = receipt.logs.map((local, index) => {
      const block = events[cursor++]
      assert.equal(local.logIndex, toQuantity(index))
      assert.deepEqual({ ...local, logIndex: block.logIndex }, block)
      return block
    })
  }
  assert.equal(cursor, events.length)
  assert.equal(entire.receipts.length, 130)
  assert.equal(entire.receipts[128].transactionIndex, '0x80')
  assert.equal(entire.receipts[128].logs[0].logIndex, '0x80')
  assert.equal(direct.receipts[128].logs[0].logIndex, '0x0')
  return { direct, entire }
}

async function queueApprovals(rpc, token, mintPrice) {
  await rpc('miner_stop')
  const [from, spender] = await rpc('eth_accounts')
  for (let i = 1; i <= 128; i++) {
    await rpc('eth_sendTransaction', {
      from, to: token, gas: '0x10000', gasPrice: toQuantity(BigInt(mintPrice) + 1n),
      data: abi.encodeFunctionData('approve', [spender, i]),
    })
  }
}

async function alternative(branch, scenario) {
  const chainId = scenario === 'chain' ? 31338 : 31337
  const fetchBlock = n => branch.provider.request({
    method: 'eth_getBlockByNumber', params: [toQuantity(n), true],
  })
  const when = new Date(Number((await fetchBlock(0)).timestamp) * 1000)
  const provider = ganache.provider({
    chain: { chainId, networkId: chainId, hardfork: 'shanghai', time: when },
    wallet: { deterministic: true, totalAccounts: 6 },
    miner: { timestampIncrement: 1 },
    logging: { quiet: true },
  })
  const rpc = (method, ...params) => provider.request({ method, params })
  try {
    const start = Number(branch.anchor.number)
    const head = Number(branch.blocks.at(-1).number)
    for (let n = 1; n <= head; n++) {
      const { transactions } = await fetchBlock(n)
      assert(transactions.length <= 1)
      // Same signed transaction contents, but mined one block later.
      if (scenario === 'block' && n === start + 1) await rpc('evm_mine')
      if (!transactions.length) {
        await rpc('evm_mine')
        continue
      }
      const [tx] = transactions
      const call = { from: tx.from, value: tx.value, gas: tx.gas, gasPrice: tx.gasPrice, data: tx.input }
      if (tx.to) call.to = tx.to
      // Same CCTP calldata, successful receipt and balances, different transaction.
      if (scenario === 'transaction' && n === start + 1)
        call.gasPrice = toQuantity(BigInt(call.gasPrice) + 1n)
      if (scenario === 'busy' && n === start + 1)
        await queueApprovals(rpc, branch.decimals.token, call.gasPrice)
      const hash = await rpc('eth_sendTransaction', call)
      if (scenario === 'busy' && n > start) await rpc('evm_mine')
      assert.equal((await rpc('eth_getTransactionReceipt', hash)).status, '0x1')
    }
    const value = await observations(rpc, branch, start)
    assert.deepEqual(value.balances.slice(-2).map(x => x.result), branch.balances.slice(-2).map(x => x.result))
    if (scenario === 'busy') {
      assert.deepEqual(value.transactions.slice(-2).map(x => x.hash), branch.transactions.map(x => x.hash))
      return await busyViews(rpc, value, start)
    }
    assert.equal(value.receipts.length, branch.receipts.length)
    assert.deepEqual(value.transactions.map(x => x.input), branch.transactions.map(x => x.input))
    if (scenario === 'chain') assert.notEqual(value.chainId, branch.chainId)
    else assert.equal(value.anchor.hash, branch.anchor.hash)
    if (scenario === 'block')
      assert.deepEqual(value.transactions.map(x => x.hash), branch.transactions.map(x => x.hash))
    else assert.notEqual(value.transactions[0].hash, branch.transactions[0].hash)
    assert.notEqual(value.receipts[0].blockHash, branch.receipts[0].blockHash)
    return value
  } finally {
    await provider.disconnect()
  }
}

assert.equal(process.argv.length, 3)
const out = process.argv[2]
mkdirSync(out)
const write = (name, obj) =>
  writeFileSync(join(out, name + '.json'), JSON.stringify(obj, null, 2) + '\n', { flag: 'wx' })
const original = await withFixture(async ({ destination }) => {
  for (const kind of ['transaction', 'block', 'chain']) write(kind, await alternative(destination, kind))
  const { direct, entire } = await alternative(destination, 'busy')
  write('direct', direct)
  write('entire', entire)
})
for (const [name, value] of Object.entries(original)) write(name, value)
