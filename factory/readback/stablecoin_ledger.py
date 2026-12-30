"""Read the ERC-20 transfer topics and data directly from the JSON-RPC log."""
from copy import deepcopy


def numbers(value):
    if type(value) is dict:
        return {k: numbers(v) for k, v in value.items()}
    if type(value) is list:
        return list(map(numbers, value))
    return int(value, 16) if type(value) is str else value


def project(doc):
    t = numbers(dict(policy=doc["policy"], frames=doc["frames"]))
    for frame in t["frames"]:
        for block in frame["blocks"]:
            transfers = []
            for log in block["transfers"]:
                _, sender, recipient = log["topics"]
                key = dict(chainId=t["policy"]["chainId"], token=log["address"], blockHash=block["hash"],
                           txHash=log["txHash"], logIndex=log["logIndex"])
                transfers.append(dict(key=key, sender=sender, recipient=recipient, units=log["data"]))
            block["transfers"] = transfers
    return t


def reconstruct(view):
    return deepcopy(view)
