"""Join two freshly generated credit proofs. Existing proof files are never ingested."""
from pathlib import Path

from factory.acceptance.protocol import digest, natural, require
from integrations.credit.runtime import decode, kernel, lean

HERE = Path(__file__).resolve().parent
CUT = "\n-- input-0 sha256 "
VIEWS = """
namespace PairReview
open Corroboration DirectCredit
set_option maxRecDepth 65536
set_option maxHeartbeats 150000000
set_option synthInstance.maxSize 2048

def a : View := ⟨Primary.CreditBatch.bridge, Primary.CreditBatch.receipts,
  Primary.CreditBatch.merchant, Primary.CreditBatch.sharedReceipts⟩
def b : View := ⟨Peer.CreditBatch.bridge, Peer.CreditBatch.receipts,
  Peer.CreditBatch.merchant, Peer.CreditBatch.sharedReceipts⟩

theorem both : Ready a ∧ Ready b :=
  ⟨Primary.CreditBatch.result, Peer.CreditBatch.result⟩
"""
CLOSE = "\nend PairReview\n"
FIELDS = ("bridge.source", "bridge.destination", "bridge.outgoing", "bridge.incoming",
          "bridge.balances", "bridge.journal", "bridge.trace", "bridge.policy",
          "receipts", "merchant", "images")
POSITIVE = """
theorem accepted : Approved a b Primary.CreditBatch.published :=
  ⟨both.1, both.2, by decide +kernel, Primary.CreditBatch.consumed⟩

theorem sameClaims : Primary.CreditBatch.published = Peer.CreditBatch.published :=
  accepted.both.2.symm.trans Peer.CreditBatch.consumed

theorem everyCredit (row : List Nat) (h : row ∈ Primary.CreditBatch.published) :
    ∃ pay ∈ a.bridge.credits, pay ∈ b.bridge.credits ∧ row = consumption a.bridge pay ∧
      ∃ burn ∈ a.bridge.trace.burns, burn ∈ b.bridge.trace.burns ∧
        Direct a.bridge a.receipts a.merchant burn pay ∧ Direct b.bridge b.receipts b.merchant burn pay :=
  accepted.witness h
"""


def combined(first, second, order_sha):
    # Only the two child programs returned by credit.run.decide reach this path.
    shared, start, a = first.decode().partition(CUT)
    other, sep, b = second.decode().partition(CUT)
    require(start and sep and shared == other, "incompatible credit proof templates")
    extra = (HERE / "Agreement.lean").read_text(encoding="utf-8")
    require(extra.startswith("import Binding\n"), "invalid joint credit library")
    return "\n".join([shared, extra.removeprefix("import Binding\n"),
                      "-- observers-sha256 " + digest(order_sha),
                      "namespace Primary" + CUT + a, "end Primary",
                      "namespace Peer" + CUT + b, "end Peer", VIEWS])


def mismatch(work, repos, code):
    expressions = [f"decide (a.{p} = b.{p})" for p in FIELDS]
    # #eval is a proposal only. The emitted agreement or its concrete
    # refutation is always checked with decide +kernel.
    proposal = '#eval IO.println ("PAIR " ++ (Lean.toJson [' + ", ".join(expressions) + ']).compress)\n'
    result = lean(work, repos, "MeasurePair", ("import Lean\n" + code + proposal + CLOSE).encode())
    rows = [decode(row[5:]) for row in result.splitlines() if row.startswith(b"PAIR ")]
    require(len(rows) == 1 and type(rows[0]) is list and len(rows[0]) == len(FIELDS)
            and all(type(flag) is bool for flag in rows[0]), "joint probe failed")
    return next((field for field, equal in zip(FIELDS, rows[0], strict=True) if not equal), None)


def finish(code, name, header, equal_claims):
    if name is None:
        return (code + POSITIVE + CLOSE).encode()
    require(name in FIELDS, "unexpected comparison")
    if equal_claims:
        code += """
theorem sameClaims : Primary.CreditBatch.published = Peer.CreditBatch.published := by decide +kernel
"""
    if header is None:
        code += f"""
theorem different : a.{name} ≠ b.{name} := by decide +kernel
theorem refuted (rows : List (List Nat)) : ¬ Approved a b rows :=
  fun h => different (congrArg (fun v => v.{name}) h.same)
"""
    else:
        require(name in ("bridge.source", "bridge.destination"), "unexpected header")
        i = natural(header["index"])
        side = name.split(".")[1]
        for key, ident in (("primary", "a"), ("peer", "b")):
            block = header[key]
            expected = "none"
            if block:
                height = natural(block["height"])
                value = int(digest(block["hash"], prefix="0x"), 16)
                expected = f"some ⟨{height}, {value}⟩"
            code += f"""
theorem {key}Block :
    ({ident}.{name}.blocks[{i}]?).map CCTP.RPC.Header.point = {expected} := by decide +kernel
"""
        code += f"""
theorem location : a.{name}.blocks[{i}]? ≠ b.{name}.blocks[{i}]? := by decide +kernel
theorem refuted (rows : List (List Nat)) : ¬ Approved a b rows :=
  headerMismatch CCTP.RPC.Window.{side} {i} location
"""
    return (code + CLOSE).encode()


def verify(work, repos, first, second, order_sha, first_header, *, equal_claims):
    code = combined(first, second, order_sha)
    name = mismatch(work, repos, code)
    header = first_header(name)
    source = finish(code, name, header, equal_claims)
    audit = kernel(work, repos, source)
    return name, header, audit, source
