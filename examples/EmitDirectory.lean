import TrainingCase
import Quantization.Half
import StableHLO.GQAExample
import Wallet.Wire

/-! Tables used by the offline reader. All arithmetic comes from the imported projects. -/
open Lean Training.Case

private def matrix {m n : Nat} (w : Lora.Mat m n) : List (List String) :=
  (List.finRange m).map fun r => (List.finRange n).map fun c => toString (w r c)

private def conv1d : Json := Json.mkObj [
  ("base", toJson (matrix (m := 3) (n := 2) weights)),
  ("bias", toJson ((List.finRange 2).map (fun a => toString (bias a)))),
  ("input", toJson ((List.finRange 3).map (fun a => toString (encode 0 [] a)))),
  ("lora_A", toJson (matrix adapter.a)), ("lora_B", toJson (matrix adapter.b)),
  ("lora_alpha", toJson (toString adapter.alpha)), ("use_rslora", toJson false),
  ("fan_in_fan_out", toJson true), ("r", toJson (2 : Nat)),
  ("out_features", toJson (2 : Nat)), ("in_features", toJson (3 : Nat)),
  ("claimed_scale", toJson (toString adapter.scale)),
  ("claimed_merged", toJson (matrix (m := 3) (n := 2) candidate)),
  ("claimed_output", toJson ((List.finRange 2).map fun a => toString (predict correct (encode 0 []) a)))
]

private def positions : Json :=
  toJson ((Packing.packedEvents batch).map fun e =>
    Json.mkObj [("position", toJson e.position), ("prefix", toJson e.tokens),
                ("target", toJson e.target), ("good", toJson (toString (first correct e.position))),
                ("shifted", toJson (toString (first shifted e.position)))])

open StableHLO.GQA in
private def attention : Json :=
  toJson ((List.finRange (2 * 7)).map fun q =>
    [(Route.grouped.split (h := 2) (g := 7) q).1.val, (Route.tiled.split (h := 2) (g := 7) q).1.val])

open Quantization in
private def quantized : Json :=
  toJson ((List.range 256).map fun j =>
    let z : Int := Int.ofNat j - 128
    [(half 0 0).onnx z, (half 0 0).tosa z])

def main (args : List String) : IO Unit := do
  let [file] := args | throw (IO.userError "expected a wallet record")
  let raw ← IO.FS.readFile file
  let .ok t := Wallet.Wire.parse raw >>= Wallet.Wire.trace
    | throw (IO.userError "failed to parse the wallet record")
  unless t.confirmed do throw (IO.userError "unconfirmed wallet record")
  let calls := (List.range t.batch.calls.length).map fun k =>
    (t.journal.lookup k).map fun row => row.index
  IO.println (Json.mkObj [
    ("conv1d", conv1d), ("samples", toJson samples), ("training", positions),
    ("attention", attention), ("quantized", quantized), ("calls", toJson calls)
  ]).compress
