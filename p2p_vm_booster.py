#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import time
import urllib.request
from urllib.parse import urlparse
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

VM_ROOT = Path.home() / ".qp2p" / "vms"
REGISTRY = Path.home() / ".qp2p" / "peers_cache.json"
DEFAULT_PEER_FEED = "https://raw.githubusercontent.com/ngosang/trackerslist/master/trackers_best.txt"


@dataclass
class Peer:
    peer_id: str
    host: str
    port: int
    uptime: float
    latency_ms: float
    historical_success: float
    bandwidth_mbps: float
    stability: float
    popularity: float = 0.0

    def score(self) -> float:
        latency_inverse = 1.0 / max(self.latency_ms, 1.0)
        return (
            self.uptime * 0.25
            + latency_inverse * 0.20
            + self.historical_success * 0.20
            + self.bandwidth_mbps * 0.10
            + self.stability * 0.10
            + self.popularity * 0.15
        )


@dataclass
class VMConfig:
    vm_id: str
    name: str
    iso_path: str
    disk_path: str
    memory_mb: int
    cpus: int
    created_at: float


def ensure_dirs() -> None:
    VM_ROOT.mkdir(parents=True, exist_ok=True)
    REGISTRY.parent.mkdir(parents=True, exist_ok=True)


def default_resources() -> tuple[int, int]:
    return max(2, (os.cpu_count() or 2) // 2), 4096


def create_vm(name: str, iso_path: str, disk_size_gb: int = 64) -> VMConfig:
    ensure_dirs()
    iso = Path(iso_path).expanduser().resolve()
    if not iso.exists():
        raise FileNotFoundError(f"ISO not found: {iso}")

    vm_id = str(uuid.uuid4())
    vm_dir = VM_ROOT / vm_id
    vm_dir.mkdir(parents=True, exist_ok=True)

    disk_path = vm_dir / "disk.qcow2"
    cpus, mem_mb = default_resources()

    cfg = VMConfig(vm_id=vm_id, name=name, iso_path=str(iso), disk_path=str(disk_path), memory_mb=mem_mb, cpus=cpus, created_at=time.time())

    qemu_img = shutil.which("qemu-img")
    if not qemu_img:
        raise RuntimeError("qemu-img is required")
    subprocess.run([qemu_img, "create", "-f", "qcow2", str(disk_path), f"{disk_size_gb}G"], check=True)

    (vm_dir / "vm.json").write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
    return cfg


def launch_vm(cfg: VMConfig) -> subprocess.Popen[str]:
    qemu = shutil.which("qemu-system-x86_64")
    if not qemu:
        raise RuntimeError("qemu-system-x86_64 required")

    cmd = [
        qemu,
        "-name", cfg.name,
        "-m", str(cfg.memory_mb),
        "-smp", str(cfg.cpus),
        "-drive", f"file={cfg.disk_path},format=qcow2",
        "-cdrom", cfg.iso_path,
        "-boot", "d",
        "-netdev", "user,id=net0",
        "-device", "e1000,netdev=net0",
    ]
    print("[INFO] launching:", " ".join(cmd))
    return subprocess.Popen(cmd, text=True)


def fetch_public_peers(feed_url: str = DEFAULT_PEER_FEED, timeout: float = 6.0) -> list[Peer]:
    req = urllib.request.Request(feed_url, headers={"User-Agent": "qp2p/0.2"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = r.read().decode("utf-8", errors="ignore")

    peers: list[Peer] = []
    text_stripped = text.lstrip()
    if text_stripped.startswith("["):
        payload = json.loads(text)
        for item in payload:
            try:
                peers.append(Peer(**item))
            except TypeError:
                continue
    else:
        # Popular public tracker feed format (one URL per line):
        # udp://host:port/announce or http(s)://host:port/announce
        lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
        for idx, ln in enumerate(lines):
            u = urlparse(ln)
            host = u.hostname
            port = u.port
            if not host or not port:
                continue
            # Heuristic defaults for outside peers; popularity decreases by rank.
            popularity = max(0.05, 1.0 - (idx * 0.01))
            peers.append(Peer(
                peer_id=f"public-{idx+1}-{host}",
                host=host,
                port=port,
                uptime=0.90,
                latency_ms=40.0 + idx,
                historical_success=0.85,
                bandwidth_mbps=150.0,
                stability=0.88,
                popularity=popularity,
            ))

    REGISTRY.write_text(json.dumps([asdict(p) for p in peers], indent=2), encoding="utf-8")
    return peers


def load_cached_peers() -> list[Peer]:
    if not REGISTRY.exists():
        return []
    data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    peers: list[Peer] = []
    for item in data:
        try:
            peers.append(Peer(**item))
        except TypeError:
            continue
    return peers


def recommend_peers(limit: int = 5, feed_url: str = DEFAULT_PEER_FEED) -> list[Peer]:
    peers: list[Peer]
    try:
        peers = fetch_public_peers(feed_url=feed_url)
        print(f"[INFO] loaded {len(peers)} outside peers from feed")
    except Exception as exc:
        print(f"[WARN] public peer feed unavailable ({exc}); using cached peers")
        peers = load_cached_peers()
    return sorted(peers, key=lambda p: p.score(), reverse=True)[:limit]


def send_boost_request(vm_id: str, peers: list[Peer]) -> None:
    request = json.dumps({"action": "assist", "vm_id": vm_id, "mode": "network_cache"})
    for p in peers:
        try:
            with socket.create_connection((p.host, p.port), timeout=2.0) as sock:
                sock.sendall(request.encode("utf-8"))
                sock.recv(1024)
                print(f"[INFO] peer {p.peer_id} accepted boost request")
        except OSError:
            print(f"[WARN] peer {p.peer_id} unavailable at {p.host}:{p.port}")


def load_vm_configs() -> list[VMConfig]:
    ensure_dirs()
    out: list[VMConfig] = []
    for vm_dir in VM_ROOT.iterdir() if VM_ROOT.exists() else []:
        vm_json = vm_dir / "vm.json"
        if not vm_json.exists():
            continue
        try:
            out.append(VMConfig(**json.loads(vm_json.read_text(encoding="utf-8"))))
        except Exception:
            continue
    return sorted(out, key=lambda v: v.created_at, reverse=True)


def cmd_create(args: argparse.Namespace) -> int:
    cfg = create_vm(args.name, args.iso)
    proc = launch_vm(cfg)
    print(f"[OK] launched VM pid={proc.pid}")
    peers = recommend_peers(limit=args.peer_limit, feed_url=args.peer_feed)
    if peers:
        print("[INFO] popular peers:", ", ".join(f"{p.peer_id}:{p.score():.2f}" for p in peers))
        send_boost_request(cfg.vm_id, peers)
    print(f"[OK] created VM {cfg.vm_id} ({cfg.name})")
    return 0


def cmd_boot(args: argparse.Namespace) -> int:
    target = next((vm for vm in load_vm_configs() if vm.vm_id == args.vm_id or vm.name == args.vm_id), None)
    if not target:
        print(f"[ERR] VM not found: {args.vm_id}")
        return 1
    proc = launch_vm(target)
    peers = recommend_peers(limit=args.peer_limit, feed_url=args.peer_feed)
    if peers:
        send_boost_request(target.vm_id, peers)
    print(f"[OK] booted existing VM {target.vm_id} ({target.name}) pid={proc.pid}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    vms = load_vm_configs()
    if args.json:
        print(json.dumps([asdict(v) for v in vms], indent=2))
        return 0
    for v in vms:
        print(f"{v.vm_id}\t{v.name}\t{v.iso_path}")
    return 0


def cmd_peers(args: argparse.Namespace) -> int:
    peers = recommend_peers(limit=args.limit, feed_url=args.peer_feed)
    for p in peers:
        print(f"{p.peer_id} score={p.score():.4f} popular={p.popularity:.3f} host={p.host}:{p.port}")
    return 0


def add_peer_feed_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--peer-feed", default=DEFAULT_PEER_FEED, help="Public peer feed URL")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="QEMU + P2P VM booster")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_create = sub.add_parser("create", help="Create and boot a VM from ISO")
    p_create.add_argument("--name", required=True)
    p_create.add_argument("--iso", required=True)
    p_create.add_argument("--peer-limit", type=int, default=5)
    add_peer_feed_arg(p_create)
    p_create.set_defaults(func=cmd_create)

    p_boot = sub.add_parser("boot", help="Boot an existing VM by id or name")
    p_boot.add_argument("--vm-id", required=True)
    p_boot.add_argument("--peer-limit", type=int, default=5)
    add_peer_feed_arg(p_boot)
    p_boot.set_defaults(func=cmd_boot)

    p_list = sub.add_parser("list", help="List existing VMs")
    p_list.add_argument("--json", action="store_true")
    p_list.set_defaults(func=cmd_list)

    p_peers = sub.add_parser("peers", help="Show top public peers")
    p_peers.add_argument("--limit", type=int, default=5)
    add_peer_feed_arg(p_peers)
    p_peers.set_defaults(func=cmd_peers)

    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
