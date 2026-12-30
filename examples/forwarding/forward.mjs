// Run via node --input-type=module on stdin from a pinned lean-cctp checkout.
// Use the existing Solidity compiler and two in-memory EVMs unchanged.
import assert from "node:assert/strict";
import {Wallet, ZeroHash, getBytes, hexlify, keccak256, toBeHex} from "ethers";
import {compile, network, word} from "./scripts/evm.mjs";

const tokenUnits = 1_000_000n;
const jobs = [
  {order: 4101, payer: "0x22d491bde2303f2f43325b2108d26f1eaba1e32b",
   deposit: "0x" + "66".repeat(20), cap: 40n, fee: 27n, minimum: 1000,
   nonce: (1n << 223n) + 17n, expiry: 108, restricted: true},
  {order: 4102, payer: "0xe11ba2b4d45eaed5996cd0823791e0c93114882d",
   deposit: "0x" + "77".repeat(20), cap: 0n, fee: 0n, minimum: 2000,
   nonce: (1n << 255n) + 17n, expiry: 0, restricted: false}
];
const relayer = "0x" + "44".repeat(20);
const treasury = "0x" + "55".repeat(20);
const anchor = 101;
const ephemeral = Wallet.createRandom();
const artifacts = compile();
const local = {attester: ephemeral.address, treasury};
const src = await network(artifacts, {...local, chainId: 31336, domain: 0,
  owner: "0x" + "11".repeat(20), supply: 10_000_000});
const dst = await network(artifacts, {...local, chainId: 31337, domain: 6,
  owner: "0x" + "22".repeat(20), supply: 0});
for (const [x, y] of [[src, dst], [dst, src]]) {
  await x.messenger.call("addRemoteTokenMessenger", [y.domain, word(y.messenger.address)]);
}
await src.minter.call("setMaxBurnAmountPerMessage", [src.token.address, 10_000_000]);
await src.token.call("approve", [src.messenger.address, 10_000_000]);
await dst.minter.call("linkTokenPair", [dst.token.address, src.domain, word(src.token.address)]);
const route = {
  source: Number(await src.transmitter.read("localDomain")),
  destination: Number(await dst.transmitter.read("localDomain")),
  destinationChainId: dst.chainId,
  sender: src.messenger.address, receiver: dst.messenger.address,
  burnToken: src.token.address, mintToken: dst.token.address, feeRecipient: treasury
};
assert.equal(await dst.messenger.read("remoteTokenMessengers", src.domain), word(route.sender));
assert.equal(await src.messenger.read("remoteTokenMessengers", dst.domain), word(route.receiver));
assert.equal((await dst.minter.read("getLocalToken", src.domain, word(route.burnToken))).toLowerCase(),
             route.mintToken);
assert.equal((await dst.messenger.read("feeRecipient")).toLowerCase(), treasury);

const bridge = {version: 1, route, sourceTransmitter: src.transmitter.address,
  destinationTransmitter: dst.transmitter.address, sourceMinter: src.minter.address,
  burns: [], receipts: [], retries: []};
async function debit() {
  return {user: await src.token.read("balanceOf", src.owner), supply: await src.token.read("totalSupply")};
}
const sent = [];
for (const job of jobs) {
  const before = await debit();
  const tx = await src.messenger.call("depositForBurnWithHook", [
    tokenUnits + job.fee, dst.domain, word(job.payer), route.burnToken,
    job.restricted ? word(relayer) : ZeroHash, job.cap, job.minimum, toBeHex(job.order, 8)
  ]);
  const e = src.messenger.event(tx, "DepositForBurn");
  assert.equal(e.amount, tokenUnits + job.fee);
  assert.equal(e.mintRecipient, word(job.payer));
  assert.equal(e.hookData, toBeHex(job.order, 8));
  sent.push(src.transmitter.event(tx, "MessageSent").message);
  bridge.burns.push({payer: src.owner, before, after: await debit(), logs: tx.logs});
}

async function credit(job) {
  return {user: await dst.token.read("balanceOf", job.payer),
          fees: await dst.token.read("balanceOf", treasury), supply: await dst.token.read("totalSupply"),
          used: Number(await dst.transmitter.read("usedNonces", toBeHex(job.nonce, 32)))};
}
async function relay(i, patch = {}, expectRevert) {
  const job = jobs[i];
  const bytes = getBytes(sent[i]);
  assert.equal(bytes.length, 384);
  for (const [offset, size, value] of [
    [12, 32, job.nonce], [144, 4, patch.finality ?? job.minimum],
    [312, 32, patch.fee ?? job.fee], [344, 32, patch.expiry ?? job.expiry]
  ]) {
    assert(bytes.slice(offset, offset + size).every(b => b === 0));
    bytes.set(getBytes(toBeHex(value, size)), offset);
  }
  const message = hexlify(bytes);
  const before = await credit(job);
  const signature = ephemeral.signingKey.sign(keccak256(message)).serialized;
  const tx = await dst.transmitter.call("receiveMessage", [message, signature],
    {caller: relayer, number: anchor, expectRevert});
  const after = await credit(job);
  const read = {message, beneficiary: job.payer, before, after, logs: tx.logs};
  if (expectRevert) {
    assert.equal(tx.reason, expectRevert);
    assert.deepEqual(before, after);
    if (tx.reason === "Nonce already used") bridge.retries.push({...read, revertData: tx.revertData});
    return;
  }
  assert.equal(tx.value, true);
  const mint = dst.messenger.event(tx, "MintAndWithdraw");
  assert.equal(mint.mintToken.toLowerCase(), route.mintToken);
  assert.equal(mint.mintRecipient.toLowerCase(), job.payer);
  assert.equal(mint.amount, tokenUnits);
  assert.equal(mint.feeCollected, job.fee);
  assert.equal(dst.transmitter.event(tx, "MessageReceived").nonce, toBeHex(job.nonce, 32));
  bridge.receipts.push({...read, block: anchor, caller: relayer});
}

// Exercise the original boundary and replay controls before forwarding.
await relay(0, {expiry: anchor}, "Message expired and must be re-signed");
await relay(0, {fee: jobs[0].cap + 1n}, "Fee exceeds max fee");
await relay(0, {finality: 499}, "Unsupported finality threshold");
for (const i of [1, 0]) await relay(i);
for (const i of [1, 0]) await relay(i, {}, "Nonce already used");

// Keep this very same dst.token instance. These two calls are direct EVM
// calls using caller addresses, with no signed customer transaction or mining.
async function balances(number) {
  const read = async (name, ...args) => (await dst.token.call(name, args, {number})).value;
  const payers = [], merchants = [];
  for (const j of jobs) {
    payers.push(await read("balanceOf", j.payer));
    merchants.push(await read("balanceOf", j.deposit));
  }
  return {payers, merchants, fees: await read("balanceOf", treasury), supply: await read("totalSupply")};
}
const opening = await balances(anchor);
assert.deepEqual(opening, {payers: [tokenUnits, tokenUnits], merchants: [0n, 0n],
                           fees: 27n, supply: 2n * tokenUnits + 27n});
const calls = [];
for (const [i, job] of jobs.entries()) {
  const number = anchor + i + 1;
  const before = await balances(number);
  const amount = before.payers[i];
  assert.equal(amount, tokenUnits);
  const tx = await dst.token.call("transfer", [job.deposit, amount], {caller: job.payer, number});
  assert.equal(tx.value, true);
  assert.equal(tx.logs.length, 1);
  const e = dst.token.event(tx, "Transfer");
  assert.equal(e.from.toLowerCase(), job.payer);
  assert.equal(e.to.toLowerCase(), job.deposit);
  assert.equal(e.value, amount);
  const after = await balances(number);
  assert.equal(after.payers[i], 0n);
  assert.equal(after.merchants[i], amount);
  calls.push({number, caller: job.payer, recipient: job.deposit, amount, before, after, logs: tx.logs});
}
// No subsequent token writes. Reading at 104 only supplies a synthetic head.
const closing = await balances(104);
assert.deepEqual(closing, {payers: [0n, 0n], merchants: [tokenUnits, tokenUnits],
                           fees: 27n, supply: 2n * tokenUnits + 27n});
const forward = {chainId: dst.chainId, token: dst.token.address, anchor, opening, calls, closing};
console.log(JSON.stringify({bridge, forward}, (_, value) => {
  if (typeof value !== "bigint") return value;
  assert(Number.isSafeInteger(Number(value)));
  return Number(value);
}, 2));
