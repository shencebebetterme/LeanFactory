"""Offline tests. The only HTTP server used here binds IPv4 loopback."""
from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

from factory.acceptance.protocol import encoded
from factory.projects import Failure
from .collect import collect
from .model import LOCAL, MAIN, TEST
from .transport import MAX_BODY

HERE = Path(__file__).resolve().parent
SAMPLE = HERE / "sample"


def execute(*args, code=0):
    proc = subprocess.run([sys.executable, "-BS", HERE / "collect.py", *args],
                          cwd=HERE, capture_output=True, timeout=30)
    if proc.returncode != code:
        raise AssertionError((proc.returncode, proc.stderr))
    return proc


def stored(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@contextmanager
def local_http(responses):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            requests.append((self.command, self.path, dict(self.headers)))
            status, body, extra = responses[len(requests)-1]
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            for name, value in extra.items():
                self.send_header(name, value)
            self.end_headers()
            try:
                self.wfile.write(body)
            except (ConnectionError, BrokenPipeError):
                pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True)
        thread.start()
        try:
            yield server.server_port, requests
        finally:
            server.shutdown()
            thread.join(5)


class Capture(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        files = shutil.copytree(SAMPLE, self.work / "merchant")
        self.reg, self.orders = files / "registration.json", files / "orders.json"
        self.output, self.raw = self.work / "iris", files / "curl"
        self.args = [self.reg, self.orders, self.output]
        self.static = stored(files)

    def original(self, n):
        return self.static[f"curl/{n:03d}.body"]

    def write(self, n, body):
        (self.raw / f"{n:03d}.body").write_bytes(encoded(body))

    def produce(self, **kw):
        return collect(*self.args, archive=self.raw, **kw)

    def chain(self, host):
        registration, orders = json.loads(self.reg.read_bytes()), json.loads(self.orders.read_bytes())
        source, destination = (1, 8453) if host == MAIN else (11155111, 84532)
        registration["sourceChainId"] = source
        registration["route"]["destinationChainId"] = destination
        for o in orders:
            o["chainId"] = destination
        self.reg.write_bytes(encoded(registration))
        self.orders.write_bytes(encoded(orders))

    def test_cli_roundtrip_and_file_binding(self):
        result = execute(*self.args, "--archive", self.raw)
        report = json.loads(result.stdout)
        self.assertEqual((report["status"], report["origin"], report["orders"],
                          report["observations"], report["pending"]), ("complete", LOCAL, 2, 3, 0))
        expected = {f"responses/{i:03d}.json": self.original(i) for i in (1, 2, 3)}
        expected.update({p.name:p.read_bytes() for p in self.args[:2]})
        captured = stored(self.output)
        self.assertEqual(set(captured), {*expected, "responses/manifest.json"})
        self.assertEqual({k: captured[k] for k in expected}, expected)
        for name, body in captured.items():
            self.assertEqual(report["files"][name], dict(bytes=len(body), sha256=sha256(body).hexdigest()))
            self.assertEqual((self.output / name).stat().st_mode & 0o077, 0)
        self.assertEqual(execute(*self.args, "--archive", self.raw, "--verify").stdout, result.stdout)
        execute(*self.args, "--archive", self.raw, code=2)
        native = self.work / "copy"
        self.assertEqual(collect(self.reg, self.orders, native, archive=self.output / "responses"), report)
        self.assertEqual(stored(native), captured)
        for name, body in captured.items():
            file = self.output / name
            file.write_bytes(body+b"\n")
            execute(*self.args, "--archive", self.raw, "--verify", code=2)
            file.write_bytes(body)
        path = self.raw / "003.body"
        path.write_bytes(path.read_bytes()+b"\n")
        execute(*self.args, "--archive", self.raw, "--verify", code=2)

    def test_append_and_final_pending(self):
        prior = self.work / "prior"
        later = self.work / "later"
        later.mkdir()
        for ext in ("body","meta"):
            (self.raw / ("003."+ext)).rename(later / ("001."+ext))
        result = execute(self.reg, self.orders, prior, "--archive", self.raw, code=3)
        self.assertEqual(json.loads(result.stdout)["pending"], 1)
        before = stored(prior)
        report = collect(*self.args, archive=later, previous=prior)
        self.assertEqual((report["status"], report["observations"]), ("complete",3))
        self.assertEqual(stored(prior), before)
        self.assertEqual(stored(self.output)["responses/003.json"], self.original(3))
        for n, doc in enumerate([{"messages":[]}, {"messages":[{"status":"pending"}]}, {"code":404}]):
            if n == 2:
                file = later / "001.meta"
                file.write_bytes(file.read_bytes().replace(b"\t200\t",b"\t404\t"))
            (later / "001.body").write_bytes(encoded(doc))
            latest = self.work / f"pending-{n}"
            result = execute(self.reg, self.orders, latest, "--archive", later, "--previous", self.output, code=3)
            self.assertEqual(json.loads(result.stdout)["pending"],1)
            self.assertEqual(stored(latest)["responses/004.json"], encoded(doc))
        self.orders.write_bytes(self.orders.read_bytes()+b"\n")
        with self.assertRaisesRegex(Failure, "different merchant inputs"):
            collect(self.reg, self.orders, self.work / "changed", archive=later, previous=prior)

    def test_reject_transport_ambiguity(self):
        meta = self.raw / "003.meta"
        initial = meta.read_bytes()
        for source, dest in [(b"GET",b"POST"),(b"https:",b"http:"),(b"synthetic-local",b"iris-api.circle.com"),
                             (b"messages/0",b"messages/00"),(b"messages/0",b"messages/1"),
                             (b"?transactionHash",b"?nonce=1&transactionHash"),(b"200\t0",b"200\t1"),
                             (b"200\t0",b"307\t0"),(b"200\t0",b"429\t0"),(b"0xdb",b"0x00")]:
            meta.write_bytes(initial.replace(source,dest))
            with self.assertRaises(Failure):
                self.produce()
            self.assertFalse(self.output.exists())
        meta.write_bytes(initial)
        with self.assertRaisesRegex(Failure,"separate input"):
            collect(self.reg,self.orders,self.raw / "new",archive=self.raw)
        extra = self.raw / "notes.txt"
        extra.write_text("do not copy unrelated files")
        with self.assertRaises(Failure):
            self.produce()
        extra.unlink()
        meta.unlink()
        meta.symlink_to(self.raw / "002.meta")
        with self.assertRaises(Failure):
            self.produce()
        self.assertFalse(self.output.exists())

    def test_registration_and_scope_before_any_get(self):
        with patch("integrations.iris.collect.fetch", side_effect=AssertionError("unexpected request")):
            for host in (MAIN, TEST, LOCAL, "https://iris-api.circle.com", "127.0.0.1", "iris-api.circle.com/",
                         "iris-api.circle.com:443", "user:secret@iris-api.circle.com", "iris-api.circle.com.attacker"):
                with self.assertRaises(Failure):
                    collect(*self.args, live=host)
            self.chain(TEST)
            with self.assertRaises(Failure):
                collect(*self.args, live=MAIN)
            a, b = self.reg.read_bytes(), self.orders.read_bytes()
            for mutate in [
                lambda r, o: r.update(links=[]),
                lambda r, o: r.update(sourceChainId=True),
                lambda r, o: r["route"].update(destination=0),
                lambda r, o: r["route"].update(destinationChainId=8453),
                lambda r, o: r["route"].update(source=7),
                lambda r, o: r.update(sourceMinter=r["sourceTransmitter"]),
                lambda r, o: r.update(destinationDepth=0),
                lambda r, o: o.append(o[0]),
                lambda r, o: o[1].update(order=o[0]["order"]),
                lambda r, o: o[0].update(transactionHash=o[1]["transactionHash"]),
                lambda r, o: o[1].update(transactionHash="0x"+"11"*32+"?x=1"),
                lambda r, o: o[0].update(net=True),
                lambda r, o: o[0].update(chainId=8453),
                lambda r, o: o[0].update(token="0x"+"01"*20),
            ]:
                r, o = json.loads(a), json.loads(b)
                mutate(r, o)
                self.reg.write_bytes(encoded(r))
                self.orders.write_bytes(encoded(o))
                with self.assertRaises(Failure):
                    collect(*self.args, live=TEST)
            self.assertFalse(self.output.exists())

    def test_payload_consistency(self):
        # Every semantic intervention is made in a known local sample.
        other_hash = json.loads(self.original(2))["messages"][0]["destinationMintTxHash"]
        for change in [
            lambda d,m: d.update(sourceTxHash="0x"+"ab"*32),
            lambda d,m: d["messages"].append(m),
            lambda d,m: m.update(status="pending"),
            lambda d,m: m.update(cctpVersion=1),
            lambda d,m: m.update(eventNonce="17"),
            lambda d,m: m.update(attestation="0x"),
            lambda d,m: m.update(attestation="0x"+"00"*65),
            lambda d,m: m.update(message=m["message"][:-2]),
            lambda d,m: m.update(forwardTxHash="0x"+"44"*32),
            lambda d,m: m.update(destinationMintTxHash=other_hash),
            lambda d,m: m["decodedMessage"].update(sender="0x"+"aa"*20),
            lambda d,m: m["decodedMessage"].update(nonce="17"),
            lambda d,m: m["decodedMessage"].update(messageBody="0x"+"00"*228),
            lambda d,m: m["decodedMessage"]["decodedMessageBody"].update(feeExecuted="0"),
            lambda d,m: m["decodedMessage"]["decodedMessageBody"].update(hookData="0x00"),
        ]:
            doc = json.loads(self.original(3))
            change(doc, doc["messages"][0])
            self.write(3, doc)
            with self.assertRaises(Failure):
                self.produce()
        for i in (3,7,11,43,75,107,108,143,147,151,183,215,247,279,311,343):
            doc = json.loads(self.original(3))
            item = doc["messages"][0]
            wire = bytearray.fromhex(item["message"][2:])
            wire[i] ^= 1
            item.update(message="0x"+wire.hex(),decodedMessage=None)
            self.write(3,doc)
            with self.assertRaises(Failure):
                self.produce()
        for body in [b'{',b'null',b'{"messages":[],"messages":[]}',b'{"amount":1.0}', b'{"amount":NaN}']:
            (self.raw / "003.body").write_bytes(body)
            result = execute(*self.args,"--archive",self.raw,code=2)
            self.assertNotIn(body,result.stderr)
            self.assertFalse(self.output.exists())

    def test_revisions_and_nonce_collision(self):
        prior = self.work / "original"
        collect(self.reg,self.orders,prior,archive=self.raw)
        doc = json.loads(self.original(3))
        item = doc["messages"][0]
        original = bytearray.fromhex(item["message"][2:])
        original[344:] = (150).to_bytes(32,"big")
        item.update(message="0x"+original.hex(),decodedMessage=None)
        self.write(3, doc)
        self.assertEqual(collect(self.reg,self.orders,self.work / "refresh",archive=self.raw,
                                 previous=prior)["observations"],6)
        original[12:44] = (1234).to_bytes(32,"big")
        item.update(message="0x"+original.hex(),eventNonce="1234")
        self.write(3,doc)
        with self.assertRaisesRegex(Failure,"inconsistent re-attestation"):
            self.produce(previous=prior)
        event = json.loads(self.original(2))["messages"][0]["eventNonce"]
        original[12:44] = bytes.fromhex(event[2:])
        item.update(message="0x"+original.hex(),eventNonce=event)
        self.write(3,doc)
        with self.assertRaisesRegex(Failure,"reused nonce"):
            self.produce()

    def test_merchant_changed_during_capture(self):
        self.chain(MAIN)
        def changing(host, path):
            self.orders.write_bytes(self.orders.read_bytes()+b"\n")
            return 200, self.original(3 if "0xdb" in path else 2)
        with patch("integrations.iris.collect.fetch", changing), self.assertRaisesRegex(Failure, "inputs changed"):
            collect(*self.args, live=MAIN)
        self.assertFalse(self.output.exists())

    def test_observation_and_output_limits(self):
        # A native manifest can never ask the collector to read an external path.
        prior = self.work / "saved"
        collect(self.reg, self.orders, prior, archive=self.raw)
        responses = prior / "responses"
        original = json.loads((responses / "manifest.json").read_bytes())
        for key, value in [("file", "../registration.json"), ("file", "002.json"), ("method", "POST"),
                           ("httpStatus", True), ("path", "/v2/messages/0?transactionHash=0x12")]:
            doc = json.loads(json.dumps(original))
            doc["requests"][0][key] = value
            (responses / "manifest.json").write_bytes(encoded(doc))
            with self.assertRaises(Failure):
                collect(*self.args, archive=responses)
            self.assertFalse(self.output.exists())
        (self.raw / "003.body").write_bytes(b"x" * (4 << 20))
        with self.assertRaises(Failure):
            self.produce()
        self.assertFalse(self.output.exists())

    @unittest.skipUnless(shutil.which("curl"), "curl is required only for the loopback export test")
    def test_curl_writeout(self):
        local = self.work / "local"
        local.mkdir()
        with local_http([(200,self.original(n),{}) for n in (1,2,3)]) as (port, requests):
            for n in (1,2,3):
                path = self.static[f"curl/{n:03d}.meta"].split(b"synthetic-local")[1].split(b"\t")[0]
                origin = f"http://127.0.0.1:{port}"
                p = subprocess.run(["curl","-q","--silent","--show-error","--noproxy","*","--proto","=http",
                                    "--max-time","5","--output",local / f"{n:03d}.body","--write-out",
                                    "%{method}\\t%{url_effective}\\t%{http_code}\\t%{num_redirects}\\n",
                                    origin + path.decode("ascii")], capture_output=True, check=True)
                # Mark the test response explicitly synthetic. No loopback
                # URL or public host is accepted for this fixture route.
                meta = p.stdout.replace(origin.encode("ascii"),b"https://synthetic-local")
                (local / f"{n:03d}.meta").write_bytes(meta)
            self.assertEqual(len(requests),3)
        self.assertEqual(stored(local),stored(self.raw))
        self.assertEqual(collect(*self.args, archive=local)["status"],"complete")

    @contextmanager
    def simulated_https(self, host, responses):
        with local_http(responses) as (port, requests):
            def local(name, number, *, timeout, context):
                self.assertEqual((name,number),(host,443))
                self.assertTrue(context.check_hostname)
                self.assertEqual(context.verify_mode,ssl.CERT_REQUIRED)
                return HTTPConnection("127.0.0.1",port,timeout=timeout)
            with patch("integrations.iris.transport.HTTPSConnection",local):
                yield requests

    def test_mocked_https_scope_and_incomplete_polls(self):
        for host in (MAIN,TEST):
            self.chain(host)
            output = self.work / host
            with self.simulated_https(host,[(200,self.original(3),{}),(200,self.original(2),{})]) as requests:
                report = collect(self.reg,self.orders,output,live=host)
                self.assertEqual((report["status"],report["origin"]),("complete",host))
                for (method,path,headers), o in zip(requests,json.loads(self.orders.read_bytes()),strict=True):
                    self.assertEqual((method,path), ("GET","/v2/messages/0?transactionHash=" + o["transactionHash"]))
                    self.assertEqual(headers["Host"],host)
                    self.assertEqual(set(headers),{"Host","Accept","Connection","Accept-Encoding"})
            with self.simulated_https(host,[(404,b'{"code":404}',{}),(200,self.original(2),{})]):
                result = collect(self.reg,self.orders,self.work/(host+"-pending"),live=host,previous=output)
                self.assertEqual((result["pending"],result["status"]),(1,"pending"))

    def test_mocked_https_failure_cleanliness(self):
        self.chain(TEST)
        for last in [(302,b"secret",{"Location":"https://other.invalid/"}),(500,b"secret",{}),
                     (200,b"{}",{"Content-Length":"2"}),(200,b"{}",{"Content-Encoding":"gzip"}),
                     (200,b"{}",{"Content-Type":"text/html"}),(200,b"x"*(MAX_BODY+1),{}),
                     (200,b'{"unknown":"secret"}',{})]:
            replies = [(200,self.original(3),{}), last]
            with self.simulated_https(TEST,replies) as requests:
                with self.assertRaises(Failure) as result:
                    collect(*self.args,live=TEST)
                self.assertNotIn("secret",str(result.exception))
                self.assertEqual(len(requests),2)
                self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
