"""Import native columnar query outputs into the Iceberg upgrade gate."""

EXECUTION = "iceberg-execution-v1"
MANIFEST = "iceberg-export-v1"
AUDIT = "iceberg-import-v1"
KEY = b"leanfactory.iceberg.execution.v1"
MAX_PARTS = 64
MAX_SOURCE = 128 << 20
MAX_ROWS = 131072
MAX_CELLS = 524288
MAX_BATCHES = 4096
