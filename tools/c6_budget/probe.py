"""C6 budget fixtures and PC-side measurement. No flash, config write or trigger API."""
import argparse
import hashlib
import json
import socket
import struct
import time
from concurrent.futures import ThreadPoolExecutor
from ipaddress import IPv4Address
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]
EMPTY = ROOT / "web/builtin/ChainPad-Configuration-Empty.json"
ADDRESS = "/budget/seq"


def osc(value):
    return dict(protocol="osc", transport="wifi", delayMs=0, address=ADDRESS, type="int", value=value)


def fixture(name, host, port):
    doc = json.loads(EMPTY.read_bytes())
    doc["network"] = dict(oscHost=str(IPv4Address(host)), oscPort=port)
    rows = [chain["actions"] for chain in doc["chains"]]
    def wait(ms):
        return dict(protocol="wait", delayMs=ms)

    if name == "runtime":
        rows[0].extend([dict(protocol="callChain", delayMs=0, targetInput=2), osc(3)])
        rows[2].extend([dict(protocol="loopStart", delayMs=0, count=2), osc(1), wait(100),
                        dict(protocol="loopEnd", delayMs=0), osc(2)])
        rows[4].append(dict(protocol="callChain", delayMs=0, targetInput=6))
        rows[6].append(wait(60000))
        rows[8].append(dict(protocol="stopOtherChains", delayMs=0))
    else:
        for i in range(224):
            row = (i // 16) * 2 if i < 208 else 26 + (i - 208) // 8
            if name == "osc":
                action = osc(i) if i < 208 else wait(0)
            else:
                action = osc(i)
                action.update(address=("/budget/" + name + f"/{i:03}/").ljust(192, "a"),
                              type="string", value=('"\\' * 64))
            rows[row].append(action)
    return doc


def compare(actual, preset, expected_network):
    expected = {key: preset[key] for key in ("schemaVersion", "chains", "encoderRotation")}
    expected["network"] = {**expected_network, **preset["network"]}
    if actual != expected:
        raise ValueError("Public configuration differs from fixture or expected network")


def get(url):
    start = time.perf_counter_ns()
    with urlopen(url.rstrip("/") + "/api/config", timeout=20) as response:
        body = response.read()
    end = time.perf_counter_ns()
    return start, end, json.loads(body)


def packet(value):
    address = (ADDRESS.encode() + b"\0").ljust(12, b"\0")
    return address + b",i\0\0" + struct.pack(">i", value)


def capture(args, sock, pool):
    # Receive after the expected final packet too: a duplicate tail is a failure.
    expected = list(range(208)) if args.fixture == "osc" else [1, 1, 2, 3]
    deadline = time.monotonic() + args.seconds
    packets = []
    future = None
    while time.monotonic() < deadline:
        sock.settimeout(max(0.001, deadline - time.monotonic()))
        try:
            data, peer = sock.recvfrom(4096)
        except socket.timeout:
            break
        if peer[0] != args.source:
            continue
        timestamp = time.perf_counter_ns()
        packets.append((timestamp, data))
        if len(packets) == 1 and args.mode == "overlap":
            future = pool.submit(get, args.url)
    ordered = [p for _, p in packets] == [packet(i) for i in expected]
    gaps = [(b[0] - a[0]) / 1e6 for a, b in zip(packets, packets[1:])]
    result = dict(matched=ordered, packets=[(t, p.hex()) for t, p in packets],
                  maxGapMs=max(gaps, default=None))
    if future:
        start, end, doc = future.result()
        result.update(getMs=(end-start)/1e6, getStartNs=start, getEndNs=end,
                      duringGET=sum(start <= t <= end for t, _ in packets))
        compare(doc, args.preset, args.network)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    gen = commands.add_parser("generate")
    gen.add_argument("directory", type=Path)
    gen.add_argument("--host", default="192.0.2.1", type=IPv4Address)
    gen.add_argument("--port", default=9000, type=int)
    check = commands.add_parser("measure")
    check.add_argument("mode", choices=["get", "osc", "overlap"])
    check.add_argument("preset_path", type=Path)
    check.add_argument("baseline", type=Path, help="original public config GET (private file)")
    check.add_argument("--url", required=True)
    check.add_argument("--source", required=True, help="C6 IPv4")
    check.add_argument("--seconds", type=int, default=30)
    check.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "generate":
        if not 1 <= args.port <= 65535:
            parser.error("invalid port")
        args.directory.mkdir(parents=True, exist_ok=True)
        for name in ("X", "Y", "osc", "runtime"):
            doc = fixture(name, args.host, args.port)
            data = (json.dumps(doc, separators=(",", ":")) + "\n").encode()
            (args.directory / (name + ".json")).write_bytes(data)
            print(name, sum(len(c["actions"]) for c in doc["chains"]), hashlib.sha256(data).hexdigest())
        return
    args.preset = json.loads(args.preset_path.read_bytes())
    args.fixture = args.preset_path.stem
    args.network = json.loads(args.baseline.read_bytes())["network"]
    if args.mode != "get" and args.fixture not in ("osc", "runtime"):
        parser.error("OSC measurement requires osc.json or runtime.json")
    with args.output.open("x", encoding="utf-8") as output:
        try:
            if args.mode == "get":
                start, end, doc = get(args.url)
                compare(doc, args.preset, args.network)
                result = dict(matched=True, getMs=(end-start)/1e6)
            else:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock, ThreadPoolExecutor(1) as pool:
                    net = args.preset["network"]
                    sock.bind((net["oscHost"], net["oscPort"]))
                    print("Receiver ready; operate the agreed inputs now.", flush=True)
                    result = capture(args, sock, pool)
            json.dump(result, output)
        except Exception as error:
            json.dump({"error": str(error)}, output)
            raise
    if not result["matched"] or (args.mode == "overlap" and not result.get("duringGET")):
        raise SystemExit("Output mismatch or no overlap; inspect record")


if __name__ == "__main__":
    main()
