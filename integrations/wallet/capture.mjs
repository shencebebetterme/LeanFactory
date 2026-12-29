// Two local Anvil worlds with the same destination transaction and different token effects.
// Uses the pinned wallet harness, local IPC, zero fees and ephemeral test accounts only.
import assert from 'node:assert/strict'
import { readFileSync, writeFileSync, mkdirSync } from 'node:fs'
import { createRequire } from 'node:module'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

assert.equal(process.argv.length, 4, 'usage: node capture.mjs ROOT FRESH_OUTPUT')
const [, , root, out] = process.argv
const localUrl = pathToFileURL(resolve(root, 'lean-wallet-calls/integration/evm/local.mjs'))
const { withAnvil, capture } = await import(localUrl)
const requireHere = createRequire(localUrl)
const { decodeEventLog, encodeFunctionData, keccak256 } = requireHere('viem')
const solc = requireHere('solc')
const source = readFileSync(new URL('Profile.sol', import.meta.url), 'utf8')
assert.match(solc.version(), /^0\.8\.35\+/)
const contracts = JSON.parse(solc.compile(JSON.stringify({
  language: 'Solidity', sources: { 'Profile.sol': { content: source } },
  settings: {
    evmVersion: 'cancun', optimizer: { enabled: true, runs: 200 },
    outputSelection: { '*': { '*': ['abi', 'evm.deployedBytecode.object'] } },
  },
}), {
  import(path) {
    assert(/^@openzeppelin\/contracts\/[A-Za-z0-9_/-]+\.sol$/.test(path))
    return { contents: readFileSync(requireHere.resolve(path), 'utf8') }
  },
}))
for (const e of contracts.errors ?? []) assert.notEqual(e.severity, 'error', e.formattedMessage)
function compile(name) {
  const { abi, evm } = contracts.contracts['Profile.sol'][name]
  return { abi, deployed: '0x' + evm.deployedBytecode.object }
}
const token = compile('FixtureToken')
const resolver = compile('FixtureResolver')
const escrow = compile('FixtureEscrow')
const base = JSON.parse(readFileSync(resolve(root, 'lean-erc7683/examples/filled.json'), 'utf8'))
const { id, maker, beneficiary, units, cap, minimum } = base.order
const [{ recipient }, { call, transfer }, { transfer: payment }] = base.events
const encode = ({ abi }, functionName, ...args) => encodeFunctionData({ abi, functionName, args })

function write(name, obj) {
  writeFileSync(resolve(out, name + '.json'), JSON.stringify(obj, null, 2) + '\n', { flag: 'wx' })
}

async function install({ rpc }, address, { deployed }) {
  await rpc('anvil_setCode', [address, deployed])
  assert.equal(await rpc('eth_getCode', [address, 'latest']), deployed)
  return keccak256(deployed)
}

async function transact({ rpc, accounts }, to, data) {
  const tx = await rpc('eth_sendTransaction', [{ from: accounts[0], to, data, gas: '0x300000' }])
  const receipt = await rpc('eth_getTransactionReceipt', [tx])
  assert.equal(receipt.status, '0x1')
  return receipt
}

async function read({ rpc }, to, method, ...args) {
  const data = encode(token, method, ...args)
  return BigInt(await rpc('eth_call', [{ to, data }, 'latest'])).toString()
}

function movement(chainId, log) {
  const { eventName, args } = decodeEventLog({ abi: token.abi, ...log })
  assert.equal(eventName, 'Transfer')
  return {
    chainId: String(chainId), token: log.address, from: args.from.toLowerCase(),
    to: args.to.toLowerCase(), amount: String(args.value),
  }
}

async function deliver(gateway, name) {
  return withAnvil({ chainId: 10 }, async local => {
    const { rpc, accounts, chainId } = local
    const from = accounts[0]
    const target = call.to
    const gatewayCode = await install(local, target, gateway)
    const tokenCode = await install(local, transfer.token, token)
    await transact(local, transfer.token, encode(token, 'seed', from, 1500n))
    await transact(local, transfer.token, encode(token, 'approve', target, BigInt(units)))
    const quantity = (key, ...args) => read(local, transfer.token, key, ...args)
    const state = async () => ({
      balance: await quantity('balanceOf', from), allowance: await quantity('allowance', from, target),
      beneficiary: await quantity('balanceOf', beneficiary), supply: await quantity('totalSupply'),
    })
    const before = await state()
    const data = encode(gateway, 'deliver', BigInt(id), beneficiary, BigInt(units), recipient)
    assert.equal(data, call.data)
    const record = await capture(local, {
      from, target, calls: [encode(gateway, 'mark', BigInt(id)), data], atomic: true, id: '0x1001',
    })
    const [{ receipt }] = record.execution.transactions
    assert.equal(receipt.status, '0x1')
    assert.equal(receipt.logs.length, 3)
    const after = await state()
    const block = await rpc('eth_getBlockByNumber', [receipt.blockNumber, false])
    const timestamp = BigInt(block.timestamp).toString()
    const moved = movement(chainId, receipt.logs[1])
    const amount = BigInt(moved.amount)
    assert.deepEqual(after, {
      balance: String(1500n - amount), allowance: String(BigInt(units) - amount),
      beneficiary: moved.amount, supply: '1500',
    })
    write(name, record)
    return {
      gatewayCode, tokenCode, before, after, moved, timestamp,
      tx: receipt.transactionHash, block: receipt.blockHash,
    }
  })
}

mkdirSync(out)
const full = await deliver(compile('Gateway'), 'full')
const short = await deliver(compile('ShortGateway'), 'short')
assert.equal(full.tx, short.tx)
assert.notEqual(full.block, short.block)
assert.equal(full.moved.amount, units)
assert.equal(BigInt(short.moved.amount), BigInt(units) - 1n)
write('destination', { full, short })

// Only the full delivery is relayed. Pairing the short observation with
// this valid record later is a negative test, not an executed payout.
await withAnvil({ chainId: 1 }, async local => {
  const { rpc, chainId } = local
  const resolverCode = await install(local, base.request.params[0].to, resolver)
  const tokenCode = await install(local, payment.token, token)
  const escrowCode = await install(local, payment.from, escrow)
  await transact(local, payment.token, encode(token, 'seed', payment.from, BigInt(cap)))
  const result = await rpc(base.request.method, base.request.params)
  assert.equal(result, base.response.result, 'Solidity resolver differs from the viem fixture')
  const balance = who => read(local, payment.token, 'balanceOf', who)
  const state = async () => ({
    escrow: await balance(payment.from), maker: await balance(maker),
    recipient: await balance(recipient), supply: await read(local, payment.token, 'totalSupply'),
  })
  const before = await state()
  const data = encode(escrow, 'settle', recipient, maker)
  const { transactionHash, blockHash, blockNumber, logs, status } = await transact(local, payment.from, data)
  const after = await state()
  assert.deepEqual(after, {
    escrow: '0', maker: String(BigInt(cap) - BigInt(minimum)), recipient: minimum, supply: cap,
  })
  write('origin', {
    chainId, resolverCode, tokenCode, escrowCode, before, after,
    transactionHash, blockHash, blockNumber, data, status,
    logs: logs.map(({ address, topics, data, logIndex, transactionHash, removed, blockHash }) =>
      ({ address, topics, data, logIndex, transactionHash, removed, blockHash })),
  })
  const order = structuredClone(base)
  order.response.result = result
  const [, fill, pay, refund] = order.events
  fill.transfer = full.moved
  Object.assign(fill.call, {
    from: full.moved.from, timestamp: full.timestamp,
    balance: full.before.balance, allowance: full.before.allowance,
  })
  assert.equal(logs.length, 2)
  pay.transfer = movement(chainId, logs[0])
  refund.transfer = movement(chainId, logs[1])
  write('order', order)
})
console.log('Two fresh destination worlds, one local settlement. Received', full.moved.amount, short.moved.amount)
