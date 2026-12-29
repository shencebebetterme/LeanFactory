import EvmLink
import Intents.Json
import Wallet.EvmWire

open Lean

def main (args : List String) : IO Unit := do
  let order :: records := args | throw (IO.userError "expected ORDER and wallet captures")
  if records.isEmpty then throw (IO.userError "expected wallet captures")
  let raw ← IO.FS.readFile order
  let d ← IO.ofExcept (Intents.Wire.parse raw >>= Intents.Wire.record)
  for file in records do
    let text ← IO.FS.readFile file
    let x ← IO.ofExcept (Wallet.Wire.parse text >>= Wallet.Wire.capture)
    let call := SettlementLink.reconcile x.trace d
    let hit := EvmLink.verify x d
    IO.println (Json.mkObj [
      ("confirmed", toJson x.confirmed), ("call_match", toJson (call.map (·.index))),
      ("accepted", toJson hit.isSome), ("effect_match", toJson (hit.map (·.index))),
      ("transaction", toJson (hit.map (·.tx)))]).compress
