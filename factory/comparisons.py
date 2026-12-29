"""Optional sources for the other fourteen projects. The Qwen model stays local."""
import json
import os
from pathlib import Path

from .certificates import CASES, invoke

# Includes reports that producers check in memory, not only exported bytes.
EXTRA = {
    "lean-lora": CASES["lean-lora"].files + ("examples/half/run.json",),
    "lean-wallet-calls": ("examples/evm/atomic.json", "examples/evm/reverted.json",
                          "examples/evm/partial.json", "examples/evm/mismatch.json", "examples/viem/anvil.json",
                          "examples/sdk/atomic.json", "examples/viem/method-not-found.json"),
    "lean-erc7683": ("examples/filled.json", "examples/expired.json", "examples/aborted.json"),
    "lean-agent-payments": ("examples/checkout.sdk.json", "examples/checkout-review.sdk.json"),
    "lean-eth-requests": ("examples/evm-electra.json", *(
        f"examples/evm-{mode}{suffix}.json" for mode in ("encode", "produce", "queues")
        for suffix in ("", ".observed"))),
    "lean-dlpack": ("examples/numpy/transpose.json", "examples/numpy/stale.json"),
    "lean-mxfp4-convert": ("examples/pair/tiled.json", "examples/pair/row-major.json",
                           "examples/gpt_oss.json", "examples/full.json"),
    "lean-microscaling": ("examples/ggml-cpu.json", "examples/ggml-fma.json", "examples/ggml-bad-prefix.json"),
    "lean-quantization": ("examples/measured/fit.json", "examples/measured/fit.onnx",
                          "examples/measured/fit.tosa", "examples/measured/conflict.json",
                          "examples/measured/conflict.onnx"),
    "lean-quant-audit": ("examples/cpu.json", "examples/fanout.onnx", "examples/fanout.repaired.onnx"),
    "lean-crypto-tactics": ("examples/shuffle/halves.ll", "examples/shuffle/duplicate.ll"),
    "lean-ml-dsa-codec": tuple(f"examples/signature{n}.txt" for n in (44, 65, 87)),
    "lean-ml-kem-ntt": tuple(f"examples/encoding{n}.json" for n in (2, 3, 4)),
    "lean-safetensors": CASES["lean-safetensors"].files + (
        "docs/qwen-int8-block.json", "docs/qwen-int8-block-wide.json"),
}


def compare(folder: Path, venvs: Path, work: Path, match):
    name = folder.name
    python = venvs / name / ".venv/bin/python"
    fixtures = EXTRA[name]

    def run(*args, signal="", stdin=None):
        return invoke(folder, list(map(str, args)), signal=signal, stdin=stdin, timeout=1800)

    def checked(*paths):
        # Call only after the corresponding upstream tool has compared
        # its own output against these fixtures or decoded them independently.
        for path in paths:
            match(path, (folder / path).read_bytes())

    if name == "lean-lora":
        dest = work / "peft"
        run(python, "scripts/capture.py", "--out", dest)
        for path in fixtures:
            match(path, (dest / Path(path).relative_to("examples")).read_bytes())
    elif name == "lean-wallet-calls":
        run("node", "integration/evm/replay.mjs", signal="Viem experimental fallback passed 28 batches")
        checked(*fixtures)
    elif name == "lean-erc7683":
        run("node", "tests/evm.mjs", signal="7 matched histories, 53 reverts")
        checked(*fixtures)
    elif name == "lean-agent-payments":
        run("env", f"PYTHON={python}", "node", "tests/checkout_diff.mjs", signal="68 traces, 356 submissions")
        checked(*fixtures)
    elif name == "lean-eth-requests":
        match(fixtures[0], run("node", "tests/evm_diff.mjs", "--capture",
                               signal="Replayed 3 production recordings"))
        checked(*fixtures[1:])
    elif name == "lean-dlpack":
        for i, path in enumerate(fixtures):
            match(path, run(python, "tools/capture_numpy.py", *(["--stale"] if i else [])))
    elif name == "lean-mxfp4-convert":
        run(python, "-W", "error", "tests/pair_sdk.py", signal="61 outputs changed")
        checked(*fixtures[:2])
        dest = work / "full"
        fresh = json.loads(run("python3", "-S", "examples/gpt_oss.py", "--fetch", "--compare",
                               "--verify-full", "--save-full", dest))
        full = fresh.pop("full_certificates")
        for path, obj in zip(fixtures[2:], (fresh, full), strict=True):
            match(path, (json.dumps(obj, sort_keys=True, indent=2) + "\n").encode())
        run(python, "-W", "error", "tests/pair_sdk.py", "--full", dest, signal="6176186 live weights changed")
    elif name == "lean-microscaling":
        src = os.environ.get("GGML_SOURCE")
        flags = ["--checkout", src] if src else ["--download"]
        run("python3", "tests/ggml_upstream.py", *flags, "--export", work, signal="63,488 finite")
        for path in fixtures:
            match(path, (work / Path(path).name).read_bytes())
    elif name == "lean-quantization":
        # The tosa-tools executables must come from this same environment.
        run("env", f"PATH={python.parent}{os.pathsep}{os.environ['PATH']}", python,
            "tests/measured.py", "-v", "Measured.test_inexact_product_changes_two_codes",
            "Measured.test_conflict_certificate", signal="Ran 2 tests")
        checked(*fixtures)
    elif name == "lean-quant-audit":
        run(python, "tests/test_onnx.py", "ONNX.test_observe_cpu", signal="test_observe_cpu")
        match(fixtures[0], run(python, "lean-audit", "observe", fixtures[2], "examples/rows.json"))
        checked(*fixtures[1:])
    elif name == "lean-crypto-tactics":
        run("python3", "tests/shuffle.py", "--compiler", signal="Ran 2 tests")
        checked(*fixtures)
    elif name == "lean-ml-dsa-codec":
        # Only codec interoperability on the public ACVP preview.
        run("lake", "build", "compare")
        run("cargo", "build", "--locked", "--release", "--manifest-path", "interop/Cargo.toml")
        results = run("interop/target/release/mldsa-oracle", stdin=(folder / "tests/acvp.txt").read_bytes())
        run(".lake/build/bin/compare", stdin=results, signal="Matched 60 RustCrypto records")
        run("python3", "tests/signature.py")
        checked(*fixtures)
    elif name == "lean-ml-kem-ntt":
        run("python3", "scripts/keys.py", signal="3,552 public bytes")
        run("python3", "scripts/public_rows.py", signal="4 rows and 1568 public bytes")
        checked(*fixtures)
    elif name == "lean-safetensors":
        assets = venvs / name / "qwen-int8"
        model, perm = assets / "model_int8.onnx", work / "perm.onnx"
        run(python, "examples/qwen_int8_repair.py", model, perm)
        result = run(python, "examples/qwen_int8.py", "--source", assets / "model.safetensors",
                     "--onnx", model, "--reordered", perm, "--output", work / "decode",
                     "--experiment", assets / "tokenizer.json", signal="Checking 290 tensors")
        match(fixtures[0], result)
        match(fixtures[1], (work / "decode/decoding.json").read_bytes())
        run(python, "examples/capture_int8_block.py", "--source", assets / "model.safetensors",
            "--onnx", model, "--output", work / "rows")
        for path in fixtures[2:]:
            match(path, (work / "rows" / Path(path).name).read_bytes())
    else:
        raise ValueError(f"no source check for {name}")
