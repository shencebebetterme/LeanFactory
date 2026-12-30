"""Read six fixed projections, with a single database snapshot and no dynamic SQL input."""
from __future__ import annotations

import os
import re

from .records import Invalid, project, require


# Relation names, columns and limits are source constants. Only the batch is a parameter.
TABLES = (
    ("batches", "source_chain_id, source_domain, destination_domain, chain_id, token, decimals, "
                "confirmations, anchor_height, anchor_hash, order_count, view_count", "batch_id", 1),
    ("orders", "order_id, payer, deposit, due, refund_cap", "order_id", 8),
    ("bridge_journal", "order_id, nonce, beneficiary, net, chain_id, token, key_chain_id, block_number, "
                       "block_hash, tx_hash, tx_index, log_index", "order_id", 8),
    ("cuts", "view_no, chain_id, head_height, head_hash, posting_count", "view_no", 8),
    ("postings", "view_no, entry_no, chain_id, token, block_hash, tx_hash, log_index, order_id, delta",
                 "view_no, entry_no", 256),
    ("balances", "view_no, order_id, balance", "view_no, order_id", 64),
)


def read_tables(connection, batch):
    """Require mode on the server. Even an empty result must come from this transaction."""
    with connection.cursor() as cur:
        cur.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
        try:
            cur.execute("SET LOCAL search_path = pg_catalog")
            cur.execute("SET LOCAL lock_timeout = '10s'")
            cur.execute("SET LOCAL statement_timeout = '30s'")
            cur.execute("SELECT current_setting('transaction_isolation'), current_setting('transaction_read_only')")
            require(cur.fetchone() == ("repeatable read", "on"), "server did not provide a read-only snapshot")
            tables = {}
            for name, columns, order, limit in TABLES:
                # Use one extra row to detect an oversized batch without exporting a prefix.
                cur.execute(f'SELECT batch_id, {columns} FROM lf_credit.{name} '
                            f'WHERE batch_id COLLATE "C" = %s ORDER BY {order} LIMIT {limit + 1}', (batch,))
                rows = cur.fetchall()
                require(len(rows) <= limit, f"{name} exceeds the credit window size")
                fields = columns.split(", ")
                tables[name] = []
                for key, *values in rows:
                    require(key == batch, f"{name} batch mismatch")
                    record = dict(zip(fields, values, strict=True))
                    for field, value in record.items():
                        require(value is not None, f"NULL in {name}.{field}")
                    tables[name].append(record)
            return tables
        finally:
            cur.execute("ROLLBACK")


def fetch(batch):
    """No credential or database diagnostic crosses this interface."""
    service = os.environ.get("LF_PG_SERVICE", "")
    require(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,62}", service),
            "set LF_PG_SERVICE to a libpq service name")
    require(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}", batch), "invalid batch identifier")
    try:
        import psycopg
    except ImportError:
        raise Invalid("install integrations/postgres/requirements.txt") from None
    try:
        with psycopg.connect(service=service, connect_timeout=10, autocommit=True,
                             application_name="lf_credit_export", prepare_threshold=None) as connection:
            tables = read_tables(connection, batch)
    except Invalid:
        raise
    except Exception:
        # libpq, user-defined views, numeric conversion and service errors can contain
        # customer data or credentials. Do not print SQL, server diagnostics or repr.
        raise Invalid("PostgreSQL read failed, check service, access and schema") from None
    return project(tables)
