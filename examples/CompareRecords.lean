import SettlementLink
import Intents.Json
import Wallet.Wire
open Lean SettlementLink

/-! One JSON line per pair. A null match is a reconciliation decision,
not a parsing error. The two booleans report the independent checks. -/
private def result (t : Wallet.Trace) (d : Intents.Record) : Json :=
  let indices := match d.events with
    | .choose _ :: .fill a _ :: _ => candidates t a
    | _ => []
  let matchInfo := match reconcile t d with
    | some hit => Json.mkObj [("call", toJson hit.index), ("hash", toJson hit.tx)]
    | none => Json.null
  Json.mkObj [
    ("confirmed", toJson t.confirmed),
    ("accepted", toJson (decide (Intents.check d = .accepted))),
    ("candidates", toJson indices),
    ("match", matchInfo)]

private def compareRecords : List String → IO Unit
  | [] => pure ()
  | wallet :: order :: rest => do
    let w ← IO.FS.readFile wallet
    let d ← IO.FS.readFile order
    let t ← IO.ofExcept (Wallet.Wire.parse w >>= Wallet.Wire.trace)
    let doc ← IO.ofExcept (Intents.Wire.parse d >>= Intents.Wire.record)
    IO.println (result t doc).compress
    compareRecords rest
  | _ => throw (IO.userError "expected pairs of wallet and order files")

def main (args : List String) : IO Unit := do
  if args.isEmpty then throw (IO.userError "expected a wallet and an order file")
  compareRecords args
