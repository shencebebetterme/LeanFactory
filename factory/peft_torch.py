"""Optional local PEFT comparison. Use the pinned lean-lora environment."""
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import sys

from .peft import FILE, toggle
from .projects import Failure, read_json


def run(folder: Path) -> dict:
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    from peft import PeftModel
    from safetensors.torch import load, load_file
    from transformers.pytorch_utils import Conv1D

    if sys.byteorder != "little":
        raise Failure("this PEFT recording requires a little-endian CPU")
    torch.set_num_threads(1)

    class Projection(torch.nn.Module):
        def __init__(self, changed):
            super().__init__()
            self.proj = Conv1D(2, 3)
            self.load_state_dict(changed, strict=True)

        def forward(self, x):
            return self.proj(x)

    def words(xs):
        return bytes(xs.detach().contiguous().view(torch.uint8).flatten().tolist())

    raw = (folder / FILE).read_bytes()
    edited, pos = toggle(raw)
    observed = read_json(folder / "run.json")
    original = read_json(folder / "input.json")
    points = list(product(range(-2, 3), repeat=3))
    xs = torch.tensor(points, dtype=torch.float32)
    sample, basis = points.index(tuple(original)), points.index((0, 0, 1))
    with torch.inference_mode():
        base = Projection(load_file(folder / "base.safetensors"))
        adapter = PeftModel.from_pretrained(base, str(folder), local_files_only=True,
                                            autocast_adapter_dtype=False).eval()
        split = adapter(xs)
        merged = adapter.merge_and_unload(safe_merge=True)(xs)
        saved = Projection(load(raw))(xs)
        changed = Projection(load(edited))(xs)
    if words(split) != words(merged) or words(saved) != words(merged):
        raise Failure("the clean PEFT projections differ on the integer grid")
    if (words(xs[sample]).hex() != observed["input_le"] or
            words(split[sample]).hex() != observed["separate_le"] or
            words(changed[sample]).hex() != observed["merged_le"]):
        raise Failure("PEFT observation no longer matches the recorded bytes")
    if not torch.equal(saved[:, 1], changed[:, 1]) or torch.equal(saved[basis], changed[basis]):
        raise Failure("wrong PEFT basis intervention")
    if not torch.equal(saved[xs[:, 2] == 0], changed[xs[:, 2] == 0]):
        raise Failure("a zero input coefficient changed the result")
    rows = words(xs) + words(split) + words(changed)
    return dict(byteOffset=pos, editedSHA256=sha256(edited).hexdigest(), grid=len(points),
                sample=original, sampleLE=words(changed[sample]).hex(),
                basis=[0, 0, 1], beforeLE=words(saved[basis]).hex(), afterLE=words(changed[basis]).hex(),
                different=int((saved[:, 0] != changed[:, 0]).sum()),
                outputSHA256=sha256(rows).hexdigest(), wordsLE=rows.hex())


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1]).resolve()), sort_keys=True))
