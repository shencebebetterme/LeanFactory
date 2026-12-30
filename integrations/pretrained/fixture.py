"""Create two tiny, locally initialized, sharded HF checkpoints for the input regression."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import torch
from transformers import LlamaConfig, LlamaForCausalLM


def main(out):
    out.mkdir(mode=0o700)
    torch.manual_seed(2410)
    config = LlamaConfig(vocab_size=64, num_hidden_layers=2, hidden_size=32,
                         intermediate_size=96, num_attention_heads=4, num_key_value_heads=2,
                         max_position_embeddings=128, tie_word_embeddings=True)
    model = LlamaForCausalLM(config).bfloat16().eval()
    model.save_pretrained(out / "base", safe_serialization=True, max_shard_size=20000)
    model.model.layers[1].mlp.up_proj.weight.detach().view(torch.int16)[-1, -1].bitwise_xor_(1)
    model.save_pretrained(out / "candidate", safe_serialization=True, max_shard_size=20000)
    prompts = dict(train=[0, 1, 2, 3], cold=[6, 7, 8, 9, 10], warm=[6, 7, 8, 9, 11])
    (out / "workload.json").write_text(json.dumps(prompts) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
