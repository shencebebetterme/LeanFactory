"""Saved curl pairs, native response manifests and a fixed GET-only HTTPS transport."""
from __future__ import annotations

from contextlib import closing
from http.client import HTTPException, HTTPSConnection
import re
import ssl

from factory.acceptance.protocol import require
from factory.projects import Failure
from integrations.credit.runtime import decode
from .model import HOSTS, QUERY

MAX_BODY = 256 << 10
META = re.compile(rb"GET\thttps://([a-z.-]+)/([^\r\n\t ]+)\t(200|404)\t0\r?\n?")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.json")


def recordings(folder):
    """Read an already snapshotted directory. Never follow an archived URL."""
    names = {p.name for p in folder.iterdir()}
    if "manifest.json" in names:
        manifest = decode((folder / "manifest.json").read_bytes())
        require(type(manifest) is dict and manifest.keys() == {"version", "origin", "requests"} and
                type(manifest["version"]) is int and manifest["version"] == 1,
                "invalid response manifest")
        require(type(manifest["requests"]) is list and len(manifest["requests"]) <= 64,
                "too many observations")
        seen = {"manifest.json"}
        records = []
        for item in manifest["requests"]:
            require(type(item) is dict and item.keys() == {"method", "path", "httpStatus", "file"}
                    and item["method"] == "GET", "expected only GET observations")
            name = item["file"]
            require(type(name) is str and NAME.fullmatch(name) and name in names and name not in seen,
                    "unexpected response file")
            seen.add(name)
            records.append((item["path"], item["httpStatus"], (folder / name).read_bytes()))
        require(seen == names, "unlisted response files")
        return manifest["origin"], records
    count = len(names) // 2
    require(1 <= count <= 64 and names == {f"{n:03d}.{suffix}" for n in range(1, count+1)
                                           for suffix in ("body", "meta")}, "expected contiguous curl body/meta pairs")
    origins, records = set(), []
    for n in range(1, count+1):
        meta = (folder / f"{n:03d}.meta").read_bytes()
        match = META.fullmatch(meta) if len(meta) <= 512 else None
        require(match, "invalid curl metadata or unexpected redirect")
        origins.add(match[1].decode("ascii"))
        path = "/" + match[2].decode("ascii")
        records.append((path, int(match[3]), (folder / f"{n:03d}.body").read_bytes()))
    require(len(origins) == 1, "mixed response origins")
    return origins.pop(), records


def fetch(host, path):
    """A single HTTPS GET. No redirects, URL configuration, cookies or authentication."""
    require(host in HOSTS and QUERY.fullmatch(path), "unsupported Iris request")
    try:
        with closing(HTTPSConnection(host, 443, timeout=15, context=ssl.create_default_context())) as conn:
            conn.request("GET", path, headers={"Accept": "application/json", "Accept-Encoding": "identity",
                                               "Host": host, "Connection": "close"})
            response = conn.getresponse()
            require(response.status in (200, 404), "unexpected Iris HTTP status")
            types = response.headers.get_all("Content-Type", [])
            require(len(types) == 1 and types[0].partition(";")[0].strip().lower() == "application/json",
                    "expected an Iris JSON response")
            require(response.headers.get_all("Content-Encoding", ["identity"]) == ["identity"],
                    "unsupported Iris content encoding")
            sizes = response.headers.get_all("Content-Length", [])
            transfers = response.headers.get_all("Transfer-Encoding", [])
            require(not transfers or (not sizes and [v.lower() for v in transfers] == ["chunked"]),
                    "ambiguous Iris response framing")
            if sizes:
                require(len(sizes) == 1 and re.fullmatch("[0-9]{1,8}", sizes[0])
                        and 0 < int(sizes[0]) <= MAX_BODY, "invalid Iris response length")
            raw = response.read(MAX_BODY + 1)
            require(0 < len(raw) <= MAX_BODY and (not sizes or len(raw) == int(sizes[0])),
                    "truncated or oversized Iris response")
            return response.status, raw
    except (OSError, HTTPException, ValueError, OverflowError):
        raise Failure("Iris GET failed") from None
