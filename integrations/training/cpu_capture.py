"""Recreate the two small LM-head checkpoints via capture.sh in three CPU environments."""
from __future__ import annotations

import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys

os.environ.update(HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                  TOKENIZERS_PARALLELISM="false", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
import torch

HEAD = "lm_head.weight"
NORM = "model.norm.weight"
VARIANTS = ("expected", "other")
PROBE = [1, -2, 0, 1]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def write(file: Path, obj):
    with file.open("x") as dest:
        json.dump(obj, dest, indent=2, sort_keys=True, allow_nan=False)
        dest.write("\n")


def versions(pins):
    for name, target in pins.items():
        require(version(name) == target, f"expected {name}=={target}, found {version(name)}")


class Head(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.lm_head = torch.nn.Linear(4, 16, bias=False)

    def forward(self, x):
        return self.lm_head(x)


def peft_versions():
    versions({"torch": "2.16.0+cpu", "peft": "0.22.0", "transformers": "5.27.1",
              "safetensors": "0.8.0", "accelerate": "1.16.0"})


@torch.no_grad()
def adapters(root, out):
    peft_versions()
    import peft
    from safetensors.torch import save_file
    sys.path.insert(0, str(root / "lean-lora/scripts"))
    from export import normalize

    outputs = []
    for name in VARIANTS:
        folder = out / name
        folder.mkdir()
        base = Head()
        base.lm_head.weight.copy_((torch.arange(64).reshape(16, 4) % 13 - 6) / 16)
        save_file(base.state_dict(), folder / "base.safetensors")
        write(folder / "input.json", PROBE)
        config = peft.LoraConfig(target_modules=["lm_head"], r=2, lora_alpha=3, lora_dropout=0.0)
        model = peft.get_peft_model(base, config, autocast_adapter_dtype=False).eval()
        layer = model.base_model.model.lm_head
        # Both valid adapters agree on every vector with x[2] = 0.
        a = torch.tensor([[1, -1, 1 if name == "expected" else -3, 0], [0, 1, 0, -2]]) / 4
        b = (torch.arange(32).reshape(16, 2) % 7 - 3) / 4
        layer.lora_A.default.weight.copy_(a)
        layer.lora_B.default.weight.copy_(b)
        model.save_pretrained(folder, save_embedding_layers=False)
        (folder / "README.md").unlink(missing_ok=True)
        probe = torch.tensor([PROBE], dtype=torch.float32)
        before = model(probe)
        merged = model.merge_and_unload(safe_merge=True)
        require(torch.equal(before, merged(probe)), "PEFT merge changed the probe")
        outputs.append(before)
        save_file(merged.state_dict(), folder / "merged.safetensors")
        require(normalize(folder) == normalize(folder, folder / "merged.safetensors"), "bad merge")
    require(torch.equal(*outputs), "initial probes differ")


def storage(root, out):
    from huggingface_hub import save_torch_state_dict
    from safetensors.torch import load_file
    sys.path.insert(0, str(root / "lean-resharding/scripts"))
    from hf_capture import capture
    for name in VARIANTS:
        folder = out / name
        hf = folder / "hf"
        hf.mkdir()
        state = load_file(folder / "merged.safetensors")
        state[NORM] = torch.tensor([1.0, 0.75, 1.25, 1.0])
        state["optimizer.step"] = torch.tensor([42], dtype=torch.int64)
        save_torch_state_dict(state, hf, max_shard_size=256, safe_serialization=True)
        placement = {HEAD: "shard:0", NORM: "replicate"}
        record = capture(hf, placement, world=2)
        write(folder / "restore.json", record)
        (folder / "merged.safetensors").unlink()


def load_parts(folder):
    """Use the bits seen by each DCP rank. Never load the original head here."""
    restore = json.loads((folder / "restore.json").read_text())

    def tensor(part):
        require(part["dtype"] == "F32", "F32 required")
        [chunk] = part["chunks"]
        return torch.tensor(part["bits"], dtype=torch.uint32).view(torch.float32).reshape(chunk["sizes"])

    left, right = restore["ranks"]
    norm = tensor(left[NORM])
    require(torch.equal(norm, tensor(right[NORM])), "replicas differ")
    return torch.cat([tensor(left[HEAD]), tensor(right[HEAD])]), norm


def tiny_llama():
    from transformers import LlamaConfig, LlamaForCausalLM
    config = LlamaConfig(vocab_size=16, hidden_size=4, intermediate_size=8, num_hidden_layers=1,
                         num_attention_heads=1, num_key_value_heads=1, max_position_embeddings=64,
                         attn_implementation="eager", use_cache=False, tie_word_embeddings=False)
    model = LlamaForCausalLM(config).eval()
    gen = torch.Generator().manual_seed(4242)
    with torch.no_grad():
        for _, p in sorted(model.named_parameters()):
            p.copy_(torch.randint(-8, 9, p.shape, generator=gen) / 16)
    return model


def llama(root, out):
    versions({"torch": "2.8.0+cpu", "trl": "0.26.2", "transformers": "4.57.3",
              "datasets": "4.4.2", "accelerate": "1.12.0", "pyarrow": "22.0.0"})
    from safetensors.torch import save_file
    sys.path.insert(0, str(root / "lean-seq-packing/scripts"))
    from capture_sft import capture
    fixture = json.loads((root / "lean-seq-packing/examples/sft/trl.json").read_text())
    record = capture(fixture["samples"], fixture["max_length"])
    require(record == fixture, "TRL capture differs from the packing project")
    batch = {k: torch.tensor(v) for k, v in record["batch"].items()}
    n = record["trace"]["num_items_in_batch"]
    order = [i for group in record["bins"] for i in group]
    model = tiny_llama()
    results = {}
    with torch.no_grad():
        for name in VARIANTS:
            weight, norm = load_parts(out / name)
            model.lm_head.weight.copy_(weight)
            model.model.norm.weight.copy_(norm)
            observed = model(**batch, num_items_in_batch=n, output_attentions=True, output_hidden_states=True)
            visible = observed.attentions[0][0, 0] > 0
            for i, start in enumerate(record["trace"]["first_key"]):
                require(visible[i].nonzero().flatten().tolist() == list(range(start, i+1)), "attention leak")
            results[name] = observed.logits[0].contiguous()
            results[name + "_loss"] = observed.loss.view(1)
            if name == "expected":
                split = [model.model(input_ids=torch.tensor([row["input_ids"]])).last_hidden_state[0]
                         for row in record["samples"]]
                results["separate_hidden"] = torch.cat([split[i] for i in order])
                results["packed_hidden"] = observed.hidden_states[-1][0].contiguous()
                torch.testing.assert_close(results["packed_hidden"], results["separate_hidden"],
                                           rtol=0, atol=2e-6)
    save_file(results, out / "llama.safetensors")


@torch.no_grad()
def separate(root, out):
    peft_versions()
    from peft import PeftModel
    from safetensors.torch import load_file, save_file
    data = load_file(out / "llama.safetensors")
    fixture = json.loads((root / "lean-seq-packing/examples/sft/trl.json").read_text())
    targets = torch.tensor(fixture["trace"]["shifted_labels"])
    selected = targets != -100
    ref = {}
    for name in VARIANTS:
        folder = out / name
        base = Head()
        base.load_state_dict(load_file(folder / "base.safetensors"))
        model = PeftModel.from_pretrained(base, folder, autocast_adapter_dtype=False).eval()
        logits = model(data["separate_hidden"])
        torch.testing.assert_close(logits, data[name], rtol=0, atol=2e-6)
        loss = torch.nn.functional.cross_entropy(logits, targets)
        torch.testing.assert_close(loss, data[name + "_loss"][0], rtol=0, atol=2e-6)
        ref[name + "_unmerged"] = logits.contiguous()
    good, other = (data[name] for name in VARIANTS)
    require((good[selected] - other[selected]).abs().max().item() > 0.1, "no visible output change")
    require(abs(data["expected_loss"].item() - data["other_loss"].item()) > 0.001, "loss did not change")
    save_file(ref, out / "peft.safetensors")
    print("Matched real PEFT branches and packed Llama logits. Loss", *(data[n+"_loss"].item() for n in VARIANTS))


if __name__ == "__main__":
    stages = {"adapters": adapters, "storage": storage, "llama": llama, "separate": separate}
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("stage", choices=stages)
    cli.add_argument("root", type=Path)
    cli.add_argument("out", type=Path)
    args = cli.parse_args()
    torch.set_num_threads(1)
    stages[args.stage](args.root.resolve(), args.out.resolve())
