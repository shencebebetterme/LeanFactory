import ResumeSFT
import Lora.Wire
import Reshard.Restore
import Packing.SFT.Json

/-! The same executable predicate used in ResumeSFT.recovered_sft. -/
namespace CheckResume
open Lean Reshard Reshard.Dense

def load (json : String) (file : String) (raw : ByteArray) :
    Except String (Source 2 × Nat × List (Sample 2)) := do
  let [⟨2, src⟩] ← HF.parseShard file raw | throw "expected one matrix"
  unless src.name == "lm_head.weight" do throw "unexpected head"
  let trace ← Wire.parse json
  let placements ← trace.getObjVal? "placements"
  unless (← placements.getObjValAs? String src.name) == "shard:0" do throw "expected row split"
  let world ← trace.getObjValAs? Nat "world_size"
  let ranks ← (← trace.getObjVal? "ranks").getArr?
  return (src, world, ← ranks.toList.mapIdxM (HF.sample src))

def witness (m : Lora.Case) (parts : List (Sample 2)) : Json := Id.run do
  for a in List.finRange m.o do
    for b in List.finRange m.i do
      if ResumeSFT.restored m parts a b != Lora.read m.candidate a b then
        let x := Lora.basis b
        return Json.mkObj [("row", toJson a.val), ("column", toJson b.val),
          ("input", toJson (List.ofFn fun j => toString (x j))),
          ("observed", toJson (toString (ResumeSFT.logits m parts x a))),
          ("expected", toJson (toString (Lora.separate m.base m.adapter m.bias x a)))]
  return Json.null

def check (m : Lora.Case) (s : Packing.SFT.Source) (t : Packing.SFT.Trace)
    (src : Source 2) (world : Nat) (parts : List (Sample 2)) : Json :=
  Json.mkObj [
    ("merge", toJson m.valid), ("restore", toJson (verify src (.shard 0) world parts)),
    ("packing", toJson (Packing.SFT.check s t)), ("bind", toJson (ResumeSFT.binds m src)),
    ("witness", if m.valid && verify src (.shard 0) world parts && !ResumeSFT.binds m src then
      witness m parts else Json.null),
    ("accepted", toJson (ResumeSFT.accept m src 0 world parts s t))]

end CheckResume

def main (args : List String) : IO Unit := do
  let sft :: cases := args | throw (IO.userError "expected SFT file and case pairs")
  let (s, t) ← IO.ofExcept (Packing.SFT.decode (← IO.FS.readFile sft))
  let file := "model-00001-of-00002.safetensors"
  if cases.isEmpty || cases.length % 2 != 0 then throw (IO.userError "expected MODEL CHECKPOINT pairs")
  for k in [:cases.length/2] do
    let m ← IO.ofExcept (Lora.Wire.decode (← IO.FS.readFile cases[2*k]!))
    let folder : System.FilePath := cases[2*k+1]!
    let (src, n, parts) ← IO.ofExcept (CheckResume.load (← IO.FS.readFile (folder / "restore.json"))
      file (← IO.FS.readBinFile (folder / "hf" / file)))
    IO.println (CheckResume.check m s t src n parts).compress
