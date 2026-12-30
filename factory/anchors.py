"""Mandatory direct dependencies of concrete, generated proof terms."""
from dataclasses import dataclass

from .industrial import STUDIES


@dataclass(frozen=True)
class Anchor:
    result: str
    record: str
    witness: str
    rule: str


def link(namespace: str, result: str, record: str, witness: str, rule: str) -> Anchor:
    prefix = namespace + "." if namespace else ""
    return Anchor(prefix + result, prefix + record, prefix + witness, rule)


ANCHORS = {
    "lean-collectives": link("Replay", "semantics", "capture", "verdict",
                             "Collectives.accepted_semantics"),
    "lean-parquet": link("", "rowIds", "plan", "accepted", "Parquet.accepted_preserves_positions"),
    "lean-reorg": link("", "consistent", "events", "accepted", "Reorg.recovery_sound"),
    "lean-resharding": link("ResumeCapture", "reassembled", "record", "accepted",
                            "Reshard.Optimizer.next_sharded"),
    "lean-seq-packing": link("MeasuredReplay", "sourceMean", "source", "accepted",
                             "Packing.Measured.source_mean"),
    "lean-erc-vaults": link("ConcreteVault.Accrual", "reconciled", "observedCalls", "recorded",
                            "Vault.Accrual.Abi.treasury_balance"),
    "lean-moe-routing": link("Captured", "restored", "trace", "verdict", "Moe.EP.Trace.restored_exact"),
    "lean-stablehlo": link("", "reads", "request", "checked", "StableHLO.Profile.Request.same_reads"),
    "lean-lora": link("", "capturedMerge", "captured", "linked", "Lora.Peft.certified"),
    "lean-wallet-calls": link("", "certified", "sample", "accepted", "Wallet.Evm.Capture.evidence"),
    "lean-erc7683": link("ConcreteIntent", "every_prefix", "observed", "accepted",
                         "Intents.checked_prefixes"),
    "lean-ai-labs": link("Recorded", "valid", "c", "replay", "MiniAutodiff.Capture.check_iff"),
    "lean-apache-arrow": link("ArrowKeyedCase", "uniqueTake", "takeIndices", "checkedTake",
                              "Arrow.Replay.uniqueTake"),
    "lean-safetensors": link("PublishedINT8", "changes", "projections", "valid",
                             "SafeTensors.BF16.Summary.changes"),
    "lean-dlpack": link("Evidence", "allReads", "transfer", "decision", "DLPack.Handoff.same_reads"),
    "lean-mxfp4-convert": link("CheckedPair", "outputs", "dst", "decision", "ModelConversion.accepted_bf16"),
    "lean-microscaling": link("GGMLReplay", "evidence", "capture", "verdict", "MX.GGML.Capture.accepted"),
    "lean-quantization": link("MeasuredReplay", "deployment", "trace", "checked",
                              "Quantization.Measured.Trace.word_at"),
    "lean-quant-audit": link("ProjectionEvidence", "observations", "capture", "sampled",
                             "DeploymentAudit.Capture.agrees"),
    "lean-agent-payments": link("ConcreteCheckout", "accounted", "observed", "agrees",
                                "Payments.Checkout.report_safe"),
    "lean-eth-requests": link("", "certified", "groups", "accepted", "Prague.Electra.payload_sound"),
    "lean-crypto-tactics": link("Recorded", "exchange", "lanes", "verdict",
                               "CryptoAutomation.Shuffle.check_iff"),
    "lean-ml-dsa-codec": link("Recorded", "result", "wire", "verdict", "MlDsa.Rust.canonical"),
    "lean-ml-kem-ntt": link("Recorded", "result", "wire", "encoded",
                            "MlKem.Object.PackingReplay.both_encoders"),
}

for name, study in STUDIES.items():
    ANCHORS[name] = link("Replay", "result", "sample", "checked", study.library + ".sound")
