"""Local isolated Solidity deployment, independent transaction journal and SQLite cut."""

import json
from pathlib import Path
import shutil
import subprocess

from factory.acceptance.protocol import encoded
from integrations.credit.capture import sqlite_export
from integrations.rpc.capture import collect
from integrations.rpc.provider import BALANCE, guard

from .install import require
from .local import DESTINATION, OWNER, SOURCE, clean_env

HERE = Path(__file__).resolve().parent
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
SUPPLY = "0x18160ddd"
ZERO = "0x" + "00" * 20


def node(root, work, *args):
    child = subprocess.run(["node", *args], cwd=root / "lean-cctp", env=clean_env(work),
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, timeout=180, check=True)
    return child.stdout


def compile_plan(root, work):
    return json.loads(node(root, work, HERE / "compile.mjs"))


def token_call(chain, token, block, address=None):
    data = SUPPLY if address is None else BALANCE + "0" * 24 + address[2:]
    return chain.request("eth_call", [{"to": token, "data": data},
                                      {"blockHash": block["hash"], "requireCanonical": True}])


def balances(chain, token, block, accounts):
    return dict(blockHash=block["hash"], supply=int(token_call(chain, token, block)["result"], 16),
                balances=[int(token_call(chain, token, block, a)["result"], 16) for a in accounts])


def execute(plan, a, b):
    """Group the two burns into one block. Receive them in reverse order among approvals."""
    first = a.setup(plan["source"], plan["sourceReads"])
    anchor = b.setup(plan["destination"], plan["destinationReads"])
    burns = a.mine(*plan["burns"])
    a.mine()
    a.mine()
    snapshot = b.rpc("evm_snapshot")
    ap, next_ap, last_ap = plan["approvals"]
    _, standard, _, fast = b.mine(ap, plan["mints"][1], next_ap, plan["mints"][0])
    block = b.header()
    b.mine(last_ap)
    b.mine()
    selection = dict(schema=1, source=burns, destination=[fast, standard],
                     sourceAnchor=dict(height=int(first["number"], 16), hash=first["hash"]),
                     destinationTip=b.height)
    route = plan["registration"]["route"]
    src, dst = route["burnToken"], route["mintToken"]
    recipients = [o["beneficiary"] for o in plan["orders"]] + [route["feeRecipient"]]
    readback = dict(source=[balances(a, src, h, [OWNER[SOURCE]]) for h in (first, a.header())],
                    destination=[balances(b, dst, h, recipients) for h in (anchor, block, b.header())])
    for row, amount in zip(readback["source"], [10_000_000, 7_999_973], strict=True):
        require(row["supply"] == amount and row["balances"] == [amount], "source supply mismatch")
    require(readback["destination"][0]["balances"] == [0, 0, 0] and
            readback["destination"][0]["supply"] == 0, "expected empty mint token")
    for row in readback["destination"][1:]:
        require(row["supply"] == 2_000_027 and row["balances"] == [1_000_000, 1_000_000, 27],
                "destination supply or beneficiary mismatch")
    return selection, anchor, snapshot, readback


def check_modes(a, b, selection, plan, policy):
    """Read the same stable cut with all four collector modes over private IPC."""
    def reader(chain):
        def read(method, *params):
            guard(method, params)
            return chain.rpc(method, *params)
        return read

    providers = reader(a), reader(b)
    args = selection, plan["registration"], policy, providers
    baseline = collect(*args)
    for bulk, canonical in ((True, False), (False, True), (True, True)):
        require(collect(*args, bulk=bulk, canonical=canonical) == baseline,
                "different RPC observations on the same stable Anvil branch")


def replace(b, anchor, snapshot, token, first):
    """Replace the entire destination cut and check a hash-pinned read on each branch."""
    tip = b.height
    old = b.header(int(anchor["number"], 16) + 1)
    require(b.rpc("evm_revert", snapshot) is True, "could not revert Anvil snapshot")
    b.height = int(anchor["number"], 16)
    require(b.header()["hash"] == anchor["hash"], "changed anchor after rollback")
    while b.height < tip:
        b.mine(later=100)
    current = b.header(int(old["number"], 16))
    lost = token_call(b, token, old)
    fresh = token_call(b, token, current)
    require(current["hash"] != old["hash"] and lost["error"]["code"] == -32001 and
            int(fresh["result"], 16) == 0 and b.rpc("eth_getTransactionReceipt", first) is None,
            "unexpected Anvil orphaned branch behavior")
    return dict(height=int(old["number"], 16), previousHash=old["hash"], newHash=current["hash"],
                previousHashError=lost["error"]["code"], newSupply=int(fresh["result"], 16),
                originalReceipt=None)


def journal_row(order, receipt, token):
    beneficiary = order["beneficiary"]
    wanted = [TRANSFER, "0x" + "00" * 32, "0x" + "00" * 12 + beneficiary[2:]]
    [event] = [log for log in receipt["logs"] if log["topics"] == wanted and log["address"] == token]
    require(int(event["data"], 16) == order["net"] and event["removed"] is False,
            "unexpected net payment event")
    key = dict(chainId=DESTINATION, blockNumber=int(event["blockNumber"], 16),
               blockHash=event["blockHash"], transactionHash=event["transactionHash"],
               transactionIndex=int(event["transactionIndex"], 16), logIndex=int(event["logIndex"], 16))
    posting = dict(order=order["order"], nonce=order["nonce"], beneficiary=beneficiary, net=order["net"],
                   chainId=DESTINATION, token=token)
    return dict(posting=posting, key=key)


def sql_books(root, work, b, token, orders, anchor, journal, target):
    """The SQLite worker observes eth_getLogs. The verifier requests the full receipts separately."""
    start = int(anchor["number"], 16) + 1
    headers = [b.header(n) for n in range(start, b.height + 1)]
    logs = b.rpc("eth_getLogs", {"fromBlock": hex(start), "toBlock": hex(b.height),
                                 "address": token, "topics": [TRANSFER]})
    require([int(log["data"], 16) for log in logs] == [1_000_000, 1_000_000, 27],
            "unexpected merchant transfer feed")
    feed = [dict(transactionHash=tx, logs=[log for log in logs if log["transactionHash"] == tx])
            for block in headers for tx in block["transactions"]]
    view = dict(chainId=hex(DESTINATION), anchor=anchor, decimals={"token": token}, blocks=headers,
                receipts=feed)
    export = sqlite_export(root / "lean-stablecoin-ledger")
    policy = [dict(id=o["order"], payer=ZERO, deposit=o["beneficiary"], due=o["net"], refundCap=0)
              for o in orders]
    for label in ("books", "amount-only"):
        tmp = work / label
        export(tmp, [view], policy, "mint", 2, by_amount=(label == "amount-only"))
        folder = target / label
        (folder / "bridge").mkdir(parents=True)
        (folder / "bridge/journal.json").write_bytes(encoded(journal))
        (folder / "merchant").mkdir()
        for name in ("policy.json", "journal.csv", "balances.csv"):
            shutil.copyfile(tmp / name, folder / "merchant" / name)
    left, right = (target / name / "merchant" for name in ("books", "amount-only"))
    require((left / "balances.csv").read_bytes() == (right / "balances.csv").read_bytes() and
            (left / "journal.csv").read_bytes() != (right / "journal.csv").read_bytes(),
            "expected identical closing balances but a different transaction assignment")


def books(root, work, target, plan, a, b, selection, anchor):
    target.mkdir()
    (target / "transactions.json").write_bytes(encoded(selection))
    token = plan["registration"]["route"]["mintToken"]
    iris = target / "iris"
    iris.mkdir()
    orders = [dict(order=o["order"], transactionHash=burn, depositor=OWNER[SOURCE], maxFee=o["maxFee"],
                   beneficiary=o["beneficiary"], net=o["net"], chainId=DESTINATION, token=token)
              for o, burn in zip(plan["orders"], selection["source"], strict=True)]
    (iris / "orders.json").write_bytes(encoded(orders))
    (iris / "registration.json").write_bytes(encoded(plan["registration"]))
    origin = work / "origin"
    origin.mkdir()
    burns = [a.rpc("eth_getTransactionReceipt", tx) for tx in selection["source"]]
    mints = [b.rpc("eth_getTransactionByHash", tx) for tx in reversed(selection["destination"])]
    (origin / "source.json").write_bytes(encoded({"receipts": burns}))
    (origin / "destination.json").write_bytes(encoded({"transactions": mints}))
    node(root, work, "scripts/iris_fixture.mjs", origin, iris / "responses")
    journal = [journal_row(o, b.rpc("eth_getTransactionReceipt", tx), token)
               for o, tx in zip(plan["orders"], selection["destination"], strict=True)]
    sql_books(root, work, b, token, orders, anchor, journal, target)
    check_modes(a, b, selection, plan, json.loads((target / "books/merchant/policy.json").read_bytes()))
