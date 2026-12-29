import Checkpoint

/-! Emit the six byte fields independently from the typed Lean fixture. -/
def main (args : List String) : IO Unit := do
  let [path] := args | throw (IO.userError "expected a fresh output folder")
  let dst : System.FilePath := path
  IO.FS.createDir dst
  let src := Fixture.source
  let tgt := src.pack
  for (name, data) in [("source.blocks", src.blocks.bytes), ("source.scales", src.scales.bytes),
      ("source.bias", src.bias.bytes), ("target.blocks", tgt.blocks.bytes),
      ("target.scales", tgt.scales.bytes), ("target.bias", tgt.bias.bytes)] do
    IO.FS.writeBinFile (dst / name) data
