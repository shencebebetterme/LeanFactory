"""Two fresh Anvil children. All mutations use a process-identified private IPC socket."""

from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
from threading import Lock
from time import sleep

from .install import require

SOURCE, DESTINATION = 31336, 31337
GENESIS = 1735689600
# Public addresses from the sibling's isolated CCTP exercise. No key material.
OWNER = {SOURCE: "0x90f8bf6a479f320ead074411a4b0e7944ea8c9c1",
         DESTINATION: "0xffcf8fdee72ac11b5c542428b35eef5769c409f0"}
RELAY = "0xd03ea8624c8c5987235048901fb614fdca89b117"
MAX_REPLY = 16 << 20


def clean_env(work):
    return {"HOME": str(work), "PATH": os.environ["PATH"], "TMPDIR": str(work),
            "RAYON_NUM_THREADS": "2", "TOKIO_WORKER_THREADS": "2", "GIT_CONFIG_NOSYSTEM": "1"}


class LocalChain:
    def __init__(self, process, stream, chain):
        self.process, self.stream, self.chain = process, stream, chain
        self.lock = Lock()
        self.height = 0
        self.nonces = {OWNER[chain]: 0, RELAY: 0}
        self.codes = []
        require(self.rpc("web3_clientVersion") == "anvil/v1.7.1" and
                self.rpc("eth_chainId") == hex(chain) and self.rpc("eth_accounts") == [] and
                self.rpc("eth_blockNumber") == "0x0", "unexpected local genesis")
        for sender in self.nonces:
            self.rpc("anvil_setBalance", sender, hex(10**20))
            self.rpc("anvil_impersonateAccount", sender)

    def request(self, method, params):
        raw = json.dumps(dict(jsonrpc="2.0", id=1, method=method, params=params)).encode() + b"\n"
        with self.lock:
            require(self.process.poll() is None, "Anvil exited")
            self.stream.write(raw)
            self.stream.flush()
            line = self.stream.readline(MAX_REPLY)
        require(line.endswith(b"\n"), "incomplete Anvil reply")
        reply = json.loads(line)
        require(reply["jsonrpc"] == "2.0" and reply["id"] == 1 and
                (("result" in reply) != ("error" in reply)), "unexpected IPC reply")
        return reply

    def rpc(self, method, *params):
        reply = self.request(method, params)
        if "error" in reply:
            raise ValueError(f"{method} failed on private Anvil ({reply['error'].get('code')})")
        return reply["result"]

    def header(self, height=None):
        return self.rpc("eth_getBlockByNumber", hex(self.height if height is None else height), False)

    def mine(self, *calls, later=0):
        require(self.rpc("eth_chainId") == hex(self.chain), "changed local chain")
        txs = []
        for call in calls:
            sender = call["from"]
            require(sender in self.nonces and "value" not in call, "unrecognized local transaction")
            tx = dict(type="0x2", chainId=hex(self.chain), nonce=hex(self.nonces[sender]), value="0x0",
                      gas=hex(12_000_000), maxFeePerGas=hex(2_000_000_000),
                      maxPriorityFeePerGas=hex(1_000_000_000), data=call["data"])
            tx["from"] = sender
            if "to" in call:
                tx["to"] = call["to"]
            txs.append(self.rpc("eth_sendTransaction", tx))
            self.nonces[sender] += 1
        self.height += 1
        self.rpc("evm_setNextBlockTimestamp", GENESIS + self.height + later)
        self.rpc("evm_mine")
        h = self.header()
        require(h["transactions"] == txs and int(h["timestamp"], 16) == GENESIS + self.height + later,
                "unexpected local ordering or block timestamp")
        for tx, call in zip(txs, calls, strict=True):
            r = self.rpc("eth_getTransactionReceipt", tx)
            require(r["status"] == "0x1", f"revert on local {self.chain} block {self.height}")
            if "create" in call:
                require(r["contractAddress"] == call["create"], "different CREATE address")
                code = bytes.fromhex(self.rpc("eth_getCode", call["create"], "latest")[2:])
                fingerprint = sha256(code).hexdigest()
                require(code and ("runtime" not in call or fingerprint == call["runtime"]),
                        "different deployed FiatToken bytecode")
                self.codes.append(dict(contract=call["name"], address=call["create"],
                                       runtimeSHA256=fingerprint))
        return txs

    def setup(self, steps, reads):
        for step in steps:
            self.mine(step)
        anchor = self.header()
        for address, data, wanted in reads:
            r = self.rpc("eth_call", {"to": address, "data": data},
                         {"blockHash": anchor["hash"], "requireCanonical": True})
            expected = wanted if type(wanted) is int else int(wanted, 16)
            require(int(r, 16) == expected, "deployment readback mismatch")
        return anchor


@contextmanager
def launch(argv, work: Path, chain):
    require(chain in OWNER, "fixed test networks only")
    folder = work / str(chain)
    folder.mkdir(mode=0o700)
    sock = folder / "rpc.sock"
    args = [*argv, "--host", "127.0.0.1", "--port", "0", "--no-cors", "--no-mining",
            "--order", "fifo", "--hardfork", "shanghai", "--threads", "2", "--accounts", "0",
            "--timestamp", str(GENESIS), "--chain-id", str(chain), "--gas-limit", "60000000",
            "--base-fee", "0", "--ipc", sock, "--quiet"]
    p = subprocess.Popen(args, cwd=folder, env=clean_env(folder), stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        for _ in range(300):
            require(p.poll() is None, "Anvil startup failed")
            if sock.is_socket():
                break
            sleep(.02)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
            client.settimeout(30)
            client.connect(str(sock))
            cred = client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
            pid, uid, _ = struct.unpack("3i", cred)
            require(pid == p.pid and uid == os.getuid(), "unexpected IPC peer")
            with client.makefile("rwb") as stream:
                yield LocalChain(p, stream, chain)
    finally:
        if p.poll() is None:
            p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=5)
        sock.unlink(missing_ok=True)
