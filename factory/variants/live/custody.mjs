// Offline ethers replay of ERC-20, ERC-7540 and Centrifuge v3.3.0 events.
// The pinned capture supplies the deployment roles and opening balances.
// Rebuild the twelve readings and refund prefixes for derived schedules.
// This does not authenticate logs, validate calldata or re-execute contracts.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createRequire} from "node:module";
import {resolve} from "node:path";

const root = resolve(process.argv[2]);
const {Interface} = createRequire(resolve(root, "package.json"))("ethers");
const events = new Interface([
  "event Transfer(address indexed from,address indexed to,uint256 value)",
  "event DepositRequest(address indexed controller,address indexed owner,uint256 indexed id,address sender,uint256 assets)",
  "event CancelDepositRequest(address indexed controller,uint256 indexed id,address sender)",
  "event DepositClaimable(address indexed controller,uint256 indexed id,uint256 assets,uint256 shares)",
  "event CancelDepositClaimable(address indexed controller,uint256 indexed id,uint256 assets)",
  "event CancelDepositClaim(address indexed controller,address indexed receiver,uint256 indexed id,address sender,uint256 assets)",
  "event Deposit(address indexed sender,address indexed receiver,uint256 assets,uint256 shares)"
]);

const base = JSON.parse(readFileSync(resolve(root, "examples/custody.evm.json"), "utf8"));
const [asset, vault] = base.steps[0].call.logs;
const [share] = base.steps.find(s => s.action.op === "claim" && s.success).call.logs;
const {from: owner, to: escrow} = events.parseLog(asset).args;
const {to: receiver} = events.parseLog(share).args;

function replay({mode, initial, steps}) {
  assert.equal(mode, "custody-evm");
  assert.deepEqual(initial, base.initial);
  assert.ok(steps.length > 0);
  let posted = 0n, refunded = 0n, delivered = 0n;
  let requested = 0n, filled = 0n, cancelled = 0n, claimed = 0n, released = 0n;
  let locked = false, firstExcess = null, logs = 0;
  for (const [step, {call, after}] of steps.entries()) {
    for (const log of call.logs) {
      logs++;
      const {fragment, name, args: a} = events.parseLog(log);
      assert.deepEqual(events.encodeEventLog(fragment, a), {data: log.data, topics: log.topics});
      if (name === "Transfer") {
        if (log.address === asset.address && a.from === owner && a.to === escrow) posted += a.value;
        else {
          assert.equal(a.from, escrow);
          assert.equal(a.to, receiver);
          if (log.address === asset.address) refunded += a.value;
          else {
            assert.equal(log.address, share.address);
            delivered += a.value;
          }
        }
        continue;
      }
      assert.equal(log.address, vault.address);
      assert.equal(a[0], owner);
      if (a.id !== undefined) assert.equal(a.id, 0n);
      if (a.owner !== undefined) assert.equal(a.owner, owner);
      if (a.sender !== undefined) assert.equal(a.sender, owner);
      if (a.receiver !== undefined) assert.equal(a.receiver, receiver);
      if (a.shares !== undefined) assert.equal(a.shares, 2n * a.assets);
      switch (name) {
        case "DepositRequest": requested += a.assets; break;
        case "CancelDepositRequest": locked = true; break;
        case "DepositClaimable": filled += a.assets; break;
        case "CancelDepositClaimable": cancelled += a.assets; break;
        case "CancelDepositClaim": released += a.assets; break;
        case "Deposit": claimed += a.assets; break;
        default: assert.fail(name);
      }
    }
    const pending = requested - filled - cancelled, ready = filled - claimed;
    locked &&= pending > 0n;
    assert.equal(requested, posted);
    assert.equal(delivered, 2n * claimed);
    // The vault reports each pull once, even when the token pays twice.
    assert.deepEqual(after, {
      ...initial, pending: String(pending), ready: String(ready), locked,
      refund: String(cancelled - released), maxMint: String(2n * ready),
      ownerAssets: String(BigInt(initial.ownerAssets) - posted),
      escrowAssets: String(posted - refunded), receiverAssets: String(refunded),
      escrowShares: String(BigInt(initial.escrowShares) - delivered), receiverShares: String(delivered)
    }, `getter mismatch at step ${step}`);
    if (refunded > cancelled) firstExcess ??= {step, paid: String(refunded), approved: String(cancelled)};
  }
  return {logs, refunds: String(refunded), shares: String(delivered), firstExcess};
}

const docs = JSON.parse(readFileSync(0, "utf8"));
const tags = Object.keys(docs).sort();
assert.equal(tags.length, 8);
console.log(JSON.stringify(Object.fromEntries(tags.map(tag => [tag, replay(docs[tag])]))));
