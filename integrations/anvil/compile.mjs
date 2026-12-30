// Produce only a fixed test deployment from the pinned Circle Solidity builds.
// No provider, private key, user transaction or deployment file is accepted here.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

const local = name => join(process.cwd(), name)
const require = createRequire(local('package.json'))
const linker = require('solc-0612/linker.js')
const { Interface, ZeroHash, concat, getCreateAddress, getBytes, hexlify } = require('ethers')
const { compile, word } = await import(pathToFileURL(local('scripts/evm.mjs')))
const { compileFiat } = await import(pathToFileURL(local('scripts/fiat.mjs')))
const contracts = { ...compile(), ...compileFiat() }
const vectors = JSON.parse(readFileSync(local('config/plain-attestations.json'), 'utf8'))
const source = '0x90f8bf6a479f320ead074411a4b0e7944ea8c9c1'
const destination = '0xffcf8fdee72ac11b5c542428b35eef5769c409f0'
const relay = '0xd03ea8624c8c5987235048901fb614fdca89b117'
const treasury = '0x95ced938f7991cd0dfcb48f0a06a40fa1af46ebc'
const orders = [
  { order: 4101, beneficiary: '0x22d491bde2303f2f43325b2108d26f1eaba1e32b',
    net: 1000000, fee: 27, maxFee: 40, threshold: 1000, caller: word(relay) },
  { order: 4102, beneficiary: '0xe11ba2b4d45eaed5996cd0823791e0c93114882d',
    net: 1000000, fee: 0, maxFee: 0, threshold: 2000, caller: ZeroHash },
]
const checksum = bytes => createHash('sha256').update(getBytes(bytes)).digest('hex')

function setup(owner, domain) {
  const deploys = structuredClone(contracts)
  const setup = [], nonces = new Map()
  function instance(name, address) {
    const iface = new Interface(deploys[name].abi)
    const data = (fn, ...args) => iface.encodeFunctionData(fn, args)
    const call = (fn, ...args) => {
      setup.push({ from: owner, to: address, data: data(fn, ...args) })
      nonces.set(owner, (nonces.get(owner) ?? 0) + 1)
    }
    return { address, call, data }
  }
  function deploy(name, ...args) {
    const from = name === 'FiatTokenProxy' ? relay : owner
    const nonce = nonces.get(from) ?? 0
    const address = getCreateAddress({ from, nonce }).toLowerCase()
    const { abi, evm } = deploys[name]
    const data = concat(['0x' + evm.bytecode.object, new Interface(abi).encodeDeploy(args)])
    const tx = { from, create: address, name, data }
    if (name === 'FiatTokenV2_2' || name === 'FiatTokenProxy')
      tx.runtime = checksum('0x' + evm.deployedBytecode.object)
    setup.push(tx)
    nonces.set(from, nonce + 1)
    return instance(name, address)
  }
  function proxy(name, args, init) {
    const inner = deploy(name, ...args)
    const outer = deploy('AdminUpgradableProxy', inner.address, owner, inner.data('initialize', ...init))
    return instance(name, outer.address)
  }
  const mt = proxy('MessageTransmitterV2', [domain, 1],
    [owner, owner, owner, owner, [vectors.attester], 1, 4096])
  const minter = deploy('TokenMinterV2', owner)
  const library = deploy('SignatureChecker')
  const links = { 'contracts/util/SignatureChecker.sol': { SignatureChecker: library.address } }
  for (const part of ['bytecode', 'deployedBytecode']) {
    const code = deploys.FiatTokenV2_2.evm[part]
    code.object = linker.linkBytecode(code.object, links)
  }
  function initialize(t, name, symbol) {
    t.call('initialize', name, symbol, 'TEST', 6, owner, owner, owner, owner)
    t.call('initializeV2', name)
    t.call('initializeV2_1', owner)
    t.call('initializeV2_2', [], symbol)
  }
  const implementation = deploy('FiatTokenV2_2')
  initialize(implementation, 'Test implementation', 'IMPL')
  const fiat = deploy('FiatTokenProxy', implementation.address)
  const token = instance('FiatTokenV2_2', fiat.address)
  initialize(token, 'Anvil test units', 'TEST')
  if (domain === 0) {
    token.call('configureMinter', owner, 10000000)
    token.call('mint', owner, 10000000)
  }
  token.call('configureMinter', minter.address, 10000000)
  const tm = proxy('TokenMessengerV2', [mt.address, 1],
    [[owner, owner, treasury, owner, minter.address, owner], 0, [], []])
  minter.call('addLocalTokenMessenger', tm.address)
  return { setup, domain, tm, mt, minter, token }
}
const a = setup(source, 0)
const b = setup(destination, 6)
for (const [x, peer] of [[a, b], [b, a]])
  x.tm.call('addRemoteTokenMessenger', peer.domain, word(peer.tm.address))
a.minter.call('setMaxBurnAmountPerMessage', a.token.address, 10000000)
a.token.call('approve', a.tm.address, 10000000)
b.minter.call('linkTokenPair', b.token.address, a.domain, word(a.token.address))

const burns = [], mints = []
for (const row of orders) {
  const { beneficiary, net, fee, maxFee, threshold, caller } = row
  burns.push({ from: source, to: a.tm.address, data: a.tm.data('depositForBurn',
    net + fee, b.domain, word(beneficiary), a.token.address, caller, maxFee, threshold) })
  const matching = Object.keys(vectors.signatures).filter(m =>
    hexlify(getBytes(m).slice(184, 216)) === word(beneficiary))
  assert.equal(matching.length, 1)
  const [message] = matching
  assert.equal(getBytes(message).length, 376)
  row.nonce = hexlify(getBytes(message).slice(12, 44))
  mints.push({ from: relay, to: b.mt.address,
    data: b.mt.data('receiveMessage', message, vectors.signatures[message]) })
}
const approvals = [1, 2, 3].map(i => ({
  from: destination, to: b.token.address, data: b.token.data('approve', treasury, i),
}))
const registration = {
  version: 1, sourceChainId: 31336, sourceDepth: 2, destinationDepth: 2,
  sourceTransmitter: a.mt.address, destinationTransmitter: b.mt.address,
  sourceMinter: a.minter.address, destinationMinter: b.minter.address,
  route: { source: 0, destination: 6, destinationChainId: 31337,
    sender: a.tm.address, receiver: b.tm.address, burnToken: a.token.address,
    mintToken: b.token.address, feeRecipient: treasury },
}
const reads = (x, peer) => [
  [x.mt.address, x.mt.data('localDomain'), x.domain],
  [x.tm.address, x.tm.data('remoteTokenMessengers', peer.domain), peer.tm.address],
  [x.token.address, x.token.data('isMinter', x.minter.address), 1],
  [x.token.address, x.token.data('decimals'), 6],
  [x.tm.address, x.tm.data('feeRecipient'), treasury],
]
process.stdout.write(JSON.stringify({
  orders, registration, burns, mints, approvals, source: a.setup, destination: b.setup,
  sourceReads: reads(a, b),
  destinationReads: [...reads(b, a), [b.minter.address,
    b.minter.data('getLocalToken', 0, word(a.token.address)), b.token.address]],
}))
