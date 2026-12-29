"""Normalize a decoded receipt window. Assume the RPC schema and byte widths are valid."""


def _choice(value):
    if value is None:
        return None
    return [x.lower() for x in (value if isinstance(value, list) else [value])]


def _location(row):
    return dict(blockNumber=int(row["blockNumber"], 16), blockHash=row["blockHash"].lower(),
                transactionHash=row["transactionHash"].lower(), transactionIndex=int(row["transactionIndex"], 16))


def _entry(row):
    # The wire requires live logs. The Lean entry has no removed flag.
    if row["removed"] is not False:
        raise ValueError("expected a live receipt or scan log")
    return dict(**_location(row), logIndex=int(row["logIndex"], 16), address=row["address"].lower(),
                topics=[t.lower() for t in row["topics"]], data=row["data"].lower())


def _receipt(row):
    status = {"0x0": False, "0x1": True}[row["status"]]
    return dict(**_location(row), status=status, logs=[_entry(log) for log in row["logs"]])


def _block(row):
    return dict(number=int(row["number"], 16), hash=row["hash"].lower(), parentHash=row["parentHash"].lower(),
                transactions=[tx.lower() for tx in row["transactions"]],
                receipts=[_receipt(receipt) for receipt in row["receipts"]])


def project(doc: dict) -> dict:
    q = doc["query"]
    query = dict(fromBlock=int(q["fromBlock"], 16), toBlock=int(q["toBlock"], 16),
                 address=_choice(q.get("address")), topics=[_choice(slot) for slot in q.get("topics", [])])
    return dict(chainId=int(doc["chainId"], 16), query=query, blocks=[_block(block) for block in doc["blocks"]],
                observed=[_entry(log) for log in doc["observed"]])


def reconstruct(value: dict) -> dict:
    """Recover the nested Lean records from normalized RPC fields."""
    def choice(items):
        return None if items is None else ("some", list(items))

    def location(row):
        return dict(height=row["blockNumber"], blockHash=row["blockHash"],
                    txHash=row["transactionHash"], txIndex=row["transactionIndex"])

    def entry(row):
        return dict(**location(row), index=row["logIndex"], address=row["address"],
                    topics=list(row["topics"]), data=row["data"])

    def receipt(row):
        return dict(**location(row), success=row["status"], logs=[entry(e) for e in row["logs"]])

    def block(row):
        return dict(height=row["number"], hash=row["hash"], parent=row["parentHash"],
                    transactions=list(row["transactions"]), receipts=[receipt(r) for r in row["receipts"]])

    q = value["query"]
    query = dict(first=q["fromBlock"], last=q["toBlock"], addresses=choice(q["address"]),
                 topics=[choice(slot) for slot in q["topics"]])
    return dict(chainId=value["chainId"], query=query, blocks=[block(b) for b in value["blocks"]],
                observed=[entry(e) for e in value["observed"]])
