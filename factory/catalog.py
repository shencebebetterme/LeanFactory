"""Publish a bilingual project map tied to the recorded library audit."""
from __future__ import annotations

import json

from .projects import HERE, Failure, read_lock

# Each path is checked in the corresponding locked checkout by the full replay.
ENTRIES = {
    "lean-model-conversion": (
        "ModelConversion/Activation.lean", "GPT-OSS gate/up layout and affine preservation",
        "MXFP4 权重转换与有限 BF16 输入的仿射值保持"),
    "lean-dlpack": (
        "DLPack/Exchange.lean", "CPU tensor bounds, affine view comparison and capsule ownership",
        "CPU 张量读边界、视图等价和胶囊所有权"),
    "lean-deployment-audit": (
        "DeploymentAudit/Plan.lean", "All-pairing U8 × S8 repair with minimum residual mass",
        "任意配对下的量化投影修复与最小残差绝对值总和"),
    "lean-moe": (
        "Moe/RobustCapacity.lean", "Top-k ties, lossless dispatch and exact capacity under perturbations",
        "并列分数、无丢弃分发和扰动下的精确容量"),
    "lean-factory-academy": (
        "MiniGPU/LowerBound.lean", "Eight independent systems lessons with guided proof exercises",
        "八个独立教学实验，从 GPU 地址布局到 KV 缓存"),
    "lean-microscaling": (
        "Microscaling/GGML/README.md", "GGML MXFP4 × Q8_0 and per-block CPU rounding",
        "GGML 混合点积与逐块舍入"),
    "lean-agent-payments": (
        "docs/durable.zh-CN.md", "Offline AP2 and x402 with concurrent checkout and recovery",
        "并发预算提交、崩溃恢复和接收端去重"),
    "lean-vault-standards": (
        "docs/cancellation.md", "ERC-7887 cancellation accounting after partial fills",
        "异步金库部分履约后的撤销、领取与退款"),
    "lean-arrow": (
        "docs/proofs.md", "Record batches, nulls, zero-copy slices and inference outputs",
        "列式数据、空值位图、零拷贝切片和推理结果"),
    "lean-safetensors": (
        "docs/int8.md", "Checkpoint layout, AWQ and BF16 to INT8 conversion",
        "权重文件布局、AWQ 与 BF16 转 INT8"),
    "lean-quantization": (
        "docs/ONNX.md", "Integer inference, ONNX and measured prediction changes",
        "整数推理、ONNX 与预测差异"),
    "lean-stablehlo": (
        "docs/model.md", "Static rewrite validity and counterexample coordinates",
        "静态图改写与反例坐标"),
    "lean-ethereum-requests": (
        "docs/electra.md", "Execution request lists, RPC validity and commitment inputs",
        "执行层请求列表、RPC 校验与承诺输入"),
    "lean-crypto-automation": (
        "docs/design.md", "Reusable register and table proof automation",
        "寄存器与查表实现的正确性证明工具"),
    "rustcrypto-ml-dsa-codec-lean": (
        "docs/correspondence.md", "ML-DSA codec round trips and Rust correspondence",
        "ML-DSA 编解码往返与 Rust 实现对应"),
    "rustcrypto-ml-kem-ntt-lean": (
        "docs/proof.md", "ML-KEM NTT implementation correctness",
        "ML-KEM 数论变换实现正确性"),
}

GROUPS = {"new": "New repositories · 新仓库", "extended": "New work in existing repositories · 现有仓库扩展",
          "existing": "Other pinned projects · 其他已纳入项目"}


def catalog() -> str:
    pins = {p.name:p for p in read_lock()}
    audit = json.loads((HERE / "evidence/coverage.json").read_text())
    results = {row["name"]:row for row in audit["projects"]}
    if (set(pins) != set(ENTRIES) or set(pins) != set(results) or audit["errors"]
            or audit["working_tree"] or len(results) != len(audit["projects"])):
        raise Failure("expected complete project metadata and a clean audit")
    lines = ["# Projects · 项目索引", "",
             "Each project name links to the checked revision. The short hash opens a proof or guide.",
             "项目名链接到锁定的版本，短提交号链接到对应证明或指南。", ""]
    for group, heading in GROUPS.items():
        lines.extend(["## " + heading, "",
                      "| Repository | Coverage · 证明范围 | Modules | Theorems | Source |",
                      "|---|---|---:|---:|---|"])
        for name, (file,en,zh) in ENTRIES.items():
            p = pins[name]
            if p.group != group:
                continue
            result = results[name]
            if p.revision != result["revision"] or result["dirty"]:
                raise Failure(f"stale record for {name}")
            lines.append(f"| [{name}]({p.url}/tree/{p.revision}) | {en}<br>{zh} | "
                         f"{result['modules']} | {result['theorems']:,} | "
                         f"[`{p.revision[:8]}`]({p.url}/blob/{p.revision}/{file}) |")
        lines.append("")
    modules, thms = (sum(r[key] for r in results.values()) for key in ["modules","theorems"])
    lines.extend([f"**{len(results)} repositories · {modules:,} modules · {thms:,} theorem declarations**", "",
                  "Counts cover each whole library at its pinned commit. They include generated and private "
                  "lemmas and exclude the hub's [joint example](examples/README.md). "
                  "See the [audit record](evidence/coverage.json).", "",
                  "数量按每个仓库的完整库统计，包含自动生成和私有引理。总仓库的[联测证明](examples/README.zh-CN.md)"
                  "单独记录。声明数无法衡量标准覆盖率或新增工作量。", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    (HERE / "PROJECTS.md").write_text(catalog())
