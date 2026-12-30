"""Assemble only fresh child theorems and fixed local Lean definitions."""

from __future__ import annotations

from .runtime import HERE, decode, lean, require

OPEN = """
namespace CreditBatch
open DirectCredit
set_option maxRecDepth 65536
set_option maxHeartbeats 100000000
set_option synthInstance.maxSize 1024
"""
CLOSE = "\nend CreditBatch\n"
BOTH = """
abbrev bridge := Bridge.RPCReplay.sample
abbrev merchant := Merchant.Replay.sample
abbrev receipts := Cashbook.RpcReplay.capture
abbrev batch := pair bridge receipts merchant

theorem coverage : Covered bridge receipts sharedReceipts := by decide +kernel

theorem merchantInput : Cashbook.RpcReplay.sample = merchant := rfl
theorem bridgeInput : bridge.trace = Bridge.Replay.sample := rfl

theorem bothLocal : Both bridge receipts merchant :=
  ⟨Bridge.RPCReplay.result, Merchant.Replay.result, Cashbook.RpcReplay.bound⟩
"""
ACCEPT = """
theorem result : Release bridge receipts merchant sharedReceipts :=
  release (aligned bothLocal coverage (by decide +kernel)) (by decide +kernel) Cashbook.RpcReplay.closed

theorem everyShared {v : StablecoinLedger.Rpc.View} (hv : v ∈ receipts.views)
    {y : StablecoinLedger.Rpc.Block} (hy : y ∈ v.blocks)
    {a : CCTP.RPC.Call} (ha : a ∈ bridge.mints) (key : overlap v y a) :
    ∃ r ∈ sharedReceipts, r.shared a ∧ r.reflects receipts v y ∧
      r.status = a.status ∧ r.metadata a ∧ r.logs = a.logs :=
  consistent coverage result.metadata.2.2.2.2 hv hy ha key

theorem everyBurn (x : CCTP.Burn) (hx : x ∈ bridge.trace.burns) :
    ∃ payout ∈ bridge.credits, Direct bridge receipts merchant x payout :=
  result.direct x hx

theorem everyCut : EveryCut batch := result.reviewed.cuts

theorem consumed : bridge.credits.map (consumption bridge) = published := by decide +kernel

theorem everyCredit (row : List Nat) (h : row ∈ published) :
    ∃ payout ∈ bridge.credits, row = consumption bridge payout ∧
      ∃ burn ∈ bridge.trace.burns, Direct bridge receipts merchant burn payout := by
  rw [← consumed] at h
  exact result.exported h

theorem uniqueKeys :
    (bridge.credits.map fun x => (bridge.policy.route.source, x.posting.nonce)).Nodup ∧
    (bridge.credits.map fun x => (x.key.chainId, x.key.transactionHash, x.key.logIndex)).Nodup :=
  by decide +kernel
"""
PENDING = """
theorem safe : Aligned bridge receipts merchant sharedReceipts := aligned bothLocal coverage (by decide +kernel)
theorem everyCut : EveryCut batch := safe.reviewed.cuts
theorem outstanding : Totals batch := safe.reviewed.balance
theorem incomplete : ¬ Ready bridge batch := by decide +kernel
theorem withheld : ¬ Release bridge receipts merchant sharedReceipts :=
  fun h => incomplete ⟨h.paid.confirmed, h.currentDepth⟩
"""
CONFLICT = """
theorem conflict : (tests bridge receipts merchant sharedReceipts).all id = false := by decide +kernel
theorem refuted : ¬ Release bridge receipts merchant sharedReceipts := disagree conflict
"""
BRIDGE_FAULT = """
theorem rejectedBridge (c : StablecoinLedger.Rpc.Capture) (m : StablecoinLedger.Trace)
    (d : Images) : ¬ Release Bridge.RPCReplay.sample c m d :=
  fun h => Bridge.RPCReplay.refuted h.bridge
"""
MERCHANT_FAULT = """
theorem rejectedMerchant (b : CCTP.RPC.Window) (c : StablecoinLedger.Rpc.Capture)
    (d : Images) : ¬ Release b c Merchant.Replay.sample d :=
  fun h => Merchant.Replay.refuted h.merchant
"""
IRIS_FAULT = """
theorem rejectedIris (b : CCTP.RPC.Window) (c : StablecoinLedger.Rpc.Capture)
    (m : StablecoinLedger.Trace) (d : Images) :
    ¬ IrisRelease Archive.IrisReplay.sample b c m d :=
  fun h => Archive.IrisReplay.refuted h.archive
"""
IRIS_MISMATCH = """
theorem differentRegistration :
    Archive.IrisReplay.sample.window.policy ≠ Bridge.RPCReplay.sample.policy := by decide +kernel

theorem detached (c : StablecoinLedger.Rpc.Capture) (m : StablecoinLedger.Trace) (d : Images) :
    ¬ IrisRelease Archive.IrisReplay.sample Bridge.RPCReplay.sample c m d :=
  fun h => differentRegistration (congrArg CCTP.RPC.Window.policy h.attached)
"""
IRIS_BOUND = """
abbrev archive := Archive.IrisReplay.sample
theorem irisWindow : archive.window = bridge := rfl
theorem irisValid : CCTP.Iris.Valid archive := Archive.IrisReplay.result
"""
IRIS_ACCEPTED = """
theorem withIris : IrisRelease archive bridge receipts merchant sharedReceipts :=
  ⟨irisValid, irisWindow, result⟩

theorem everyIrisOrder {o : CCTP.Iris.Order} (ho : o ∈ archive.orders) :
    ∃ s r a, CCTP.Iris.Connected archive o s r a ∧
      Direct archive.window receipts merchant s.burn (a.credit archive.window.policy) :=
  withIris.trace ho
"""
PROBE = """
#eval IO.println ("CREDIT_TESTS " ++ (Lean.toJson (tests bridge receipts merchant sharedReceipts)).compress)
#eval IO.println ("CREDIT_CLOSED " ++
  (Lean.toJson [decide (Confirmed batch), StablecoinLedger.Rpc.closed merchant,
    decide (CurrentDepth bridge batch)]).compress)
#eval IO.println ("CREDIT_SHARED " ++ (Lean.toJson (differences bridge sharedReceipts)).compress)
#eval IO.println ("CREDIT_TABLE " ++ (Lean.toJson (table bridge receipts merchant)).compress)
#eval IO.println ("CREDIT_MISSING " ++ (Lean.toJson (unmatched batch)).compress)
"""


def literal(value):
    """Only bounded numbers and booleans from the typed readback enter a proof."""
    if type(value) is bool:
        return "true" if value else "false"
    if type(value) is int and value.bit_length() <= 512:
        return str(value) if value >= 0 else f"({value})"
    if type(value) is list:
        return "[" + ", ".join(map(literal, value)) + "]"
    raise ValueError("unexpected typed observation")


def _embedded(folder, filename, scope, library):
    path = folder / filename
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= 16 << 20,
            "missing local child proof")
    lines = path.read_text(encoding="utf-8").splitlines()
    require([line for line in lines if line.startswith("import ")] == ["import " + library],
            "unexpected child module imports")
    return "\n".join([f"namespace {scope}", *(line for line in lines if not line.startswith("import ")),
                      f"end {scope}\n"])


def base(work, hashes, bridge, merchant, iris):
    # The child directories are produced by this run inside a private workspace.
    parts = ["import CCTP\nimport StablecoinLedger.Rpc\n"]
    modules = ("Contract", "Receipts", "Projection", "Binding") + (("Iris",) if iris else ())
    for name in modules:
        text = (HERE / (name + ".lean")).read_text(encoding="utf-8")
        parts.append("\n".join(line for line in text.splitlines() if not line.startswith("import ")))
    # Archive file names are customer data. Only the sorted digests enter Lean.
    parts += [f"-- input-{i} sha256 {value}" for i, value in enumerate(hashes.values())]
    if bridge:
        parts.append(_embedded(work / "bridge-out", "Proof.lean", "Bridge", "CCTP"))
    if merchant:
        parts.append(_embedded(work / "merchant-out", "Proof.lean", "Merchant", "StablecoinLedger.Rpc"))
        parts.append(_embedded(work / "merchant-out", "Evidence.lean", "Cashbook", "StablecoinLedger.Rpc"))
    if iris:
        parts.append(_embedded(work / "iris-out", "Proof.lean", "Archive", "CCTP"))
    parts.append(OPEN)
    return "\n".join(parts)


def journal(gap):
    """Bind the displayed frame, occurrence, signed amount and order to the child multiplicity proof."""
    if gap is None:
        return ""
    statements = ""
    for side, op in (("extra", ">"), ("missing", "<")):
        row = gap[side]
        if row is None:
            continue
        fields = [row["chainId"], int(row["token"], 16), int(row["blockHash"], 16),
                  int(row["txHash"], 16), row["logIndex"]]
        key = "⟨" + ", ".join(map(literal, fields)) + "⟩"
        statements += f"""
def {side}Reported : StablecoinLedger.Posting := ⟨{key}, {literal(row["orderId"])}, {literal(row["delta"])}⟩
theorem {side}Witness :
    (StablecoinLedger.copies Merchant.Replay.sample {literal(gap["frame"])} {side}Reported).1 {op}
    (StablecoinLedger.copies Merchant.Replay.sample {literal(gap["frame"])} {side}Reported).2 :=
  Merchant.Replay.{side}Copies
"""
    if gap["sameTransferDifferentOrder"]:
        statements += """
theorem wrongOrder :
    extraReported.key = missingReported.key ∧ extraReported.delta = missingReported.delta ∧
    extraReported.orderId ≠ missingReported.orderId := by decide +kernel
"""
    return statements


def rejection(prefix, failures, gap=None):
    return (prefix + (BRIDGE_FAULT if "bridge" in failures else "") +
            (MERCHANT_FAULT if "merchant" in failures else "") +
            journal(gap) +
            (IRIS_FAULT if "iris" in failures else "") +
            (IRIS_MISMATCH if "registration" in failures else "") + CLOSE).encode()


def measure(work, repos, prefix):
    # A fast compiled calculation proposes the numbers. Its output is never
    # sufficient to approve a batch. The kernel checks each proposal again.
    program = ("import Lean\n" + prefix + BOTH + PROBE + CLOSE).encode()
    lines = lean(work, repos, "MeasureCredit", program).splitlines()
    values = []
    for tag in (b"TESTS", b"CLOSED", b"TABLE", b"MISSING", b"SHARED"):
        start = b"CREDIT_" + tag + b" "
        matches = [decode(line[len(start):]) for line in lines if line.startswith(start)]
        require(len(matches) == 1 and type(matches[0]) is list, "incomplete Lean observations")
        values.append(matches[0])
    flags, closed, table, missing, shared = values
    require(len(closed) == 3 and all(type(x) is bool for x in flags + closed), "invalid check list")
    require(all(type(x) is int for row in table + shared for x in row), "invalid accounting table")
    require(all(type(x) is int for x in missing), "invalid order list")
    return flags, closed, table, missing, shared


def joint(prefix, status, observations, credits, iris):
    flags, closed, table, missing, shared = observations
    facts = f"""
theorem gates : tests bridge receipts merchant sharedReceipts = {literal(flags)} := by decide +kernel
theorem progress : [decide (Confirmed batch), StablecoinLedger.Rpc.closed merchant,
    decide (CurrentDepth bridge batch)] =
    {literal(closed)} := by decide +kernel
theorem accounting : table bridge receipts merchant =
    {literal(table)} := by decide +kernel
theorem receiptComparison : differences bridge sharedReceipts =
    {literal(shared)} := by decide +kernel
theorem missing : unmatched batch = {literal(missing)} := by decide +kernel
"""
    result = {"accepted": ACCEPT, "refuted": CONFLICT, "pending": PENDING}[status]
    if status == "accepted":
        # Round-trip the exact public identifiers, independently of the numeric
        # table, to bind every exported row to one actual burn and paid Transfer.
        require(credits, "empty public credit list")
        public = [[r["sourceDomain"], int(r["nonce"], 16), r["chainId"],
                   int(r["transactionHash"], 16), r["logIndex"]] for r in credits]
        facts += f"\ndef published : List (List Nat) := {literal(public)}\n"
    if not flags[4]:
        result += """
theorem contradicted : ¬ Agrees bridge sharedReceipts := by decide +kernel
"""
    if missing:
        result += f"""
theorem witness : {literal(missing[0])} ∈ unmatched batch := by decide +kernel
theorem orderWithheld : ¬ Paid batch := missing_order witness
"""
    if iris and status == "accepted":
        result += IRIS_ACCEPTED
    return (prefix + BOTH + (IRIS_BOUND if iris else "") + facts + result + CLOSE).encode()
