"""Check compiled records against independent projections of the pinned JSON inputs."""

from importlib import import_module

from ..industrial import STUDIES
from . import (
    batchnorm, continuation, custody, groups, intent_batch,
    kv_decode, lifetime, mixed, mxfp4_shards, narrow,
    nested, overlap, pixels, public_transfer, qdq_axis,
    receipt_window, request_fork, settlement_retry, ties, vectored,
    vnni, wallet_delivery, window, workers,
)


MODELS = {
    "continuation": continuation,
    "overlap": overlap,
    "receipt-window": receipt_window,
    "groups": groups,
    "kv-decode": kv_decode,
    "window": window,
    "custody": custody,
    "workers": workers,
    "batchnorm": batchnorm,
    "intent-batch": intent_batch,
    "lifetime": lifetime,
    "mixed": mixed,
    "mxfp4-shards": mxfp4_shards,
    "narrow": narrow,
    "nested": nested,
    "pixels": pixels,
    "public-transfer": public_transfer,
    "qdq-axis": qdq_axis,
    "request-fork": request_fork,
    "settlement-retry": settlement_retry,
    "ties": ties,
    "vectored": vectored,
    "vnni": vnni,
    "wallet-delivery": wallet_delivery,
}

for name in STUDIES:
    label = name.removeprefix("lean-")
    MODELS[label] = import_module("." + label.replace("-", "_"), __name__)
