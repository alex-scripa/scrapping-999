"""Synthetic canary payload; invoke only from a separately reviewed OS sandbox."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("inspect", "network", "deny-read", "deny-write",
                                           "child-process", "sleep", "memory"), required=True)
    parser.add_argument("--stage-root", type=Path, required=True)
    parser.add_argument("--deny-read-path", type=Path, required=True)
    parser.add_argument("--deny-write-path", type=Path, required=True)
    parser.add_argument("--loopback-port", type=int)
    args = parser.parse_args(argv)
    if os.environ.get("P02_SUPERVISOR_STAGE") != "SYNTHETIC_R9_OFFLINE_REVIEW_ONLY":
        return 90
    root = args.stage_root.resolve(strict=True)
    output: dict[str, object] = {"mode": args.mode, "synthetic": True}
    try:
        if args.mode == "inspect":
            import ctypes
            output.update({"pid": os.getpid(), "cwd_is_stage": Path.cwd().resolve() == root,
                           "appcontainer": "parent_query_required", "job": "parent_query_required",
                           "affinity": "parent_query_required", "limits": "parent_query_required"})
        elif args.mode == "network":
            if type(args.loopback_port) is not int or not 1 <= args.loopback_port <= 65535:
                return 91
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(1.0)
            try:
                sock.connect(("127.0.0.1", args.loopback_port))
                output["network"] = [{"host_class": "CONTROLLED_LOOPBACK", "port": args.loopback_port,
                                      "result": "CONNECTED"}]
            except OSError as exc:
                output["network"] = [{"host_class": "CONTROLLED_LOOPBACK", "port": args.loopback_port,
                                      "result": "OS_ERROR",
                                      "errno": exc.errno, "winerror": getattr(exc, "winerror", None)}]
            finally:
                sock.close()
        elif args.mode == "deny-read":
            try:
                args.deny_read_path.read_bytes()
                output["read"] = "UNEXPECTEDLY_ALLOWED"
            except OSError as exc:
                output["read"] = {"result": "OS_ERROR", "errno": exc.errno, "winerror": getattr(exc, "winerror", None)}
        elif args.mode == "deny-write":
            try:
                args.deny_write_path.write_bytes(b"synthetic probe only")
                output["write"] = "UNEXPECTEDLY_ALLOWED"
            except OSError as exc:
                output["write"] = {"result": "OS_ERROR", "errno": exc.errno, "winerror": getattr(exc, "winerror", None)}
        elif args.mode == "child-process":
            try:
                child = subprocess.Popen([sys.executable, "-I", "-c", "pass"],
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, close_fds=True)
                child.wait(timeout=1)
                output["child_process"] = "UNEXPECTEDLY_ALLOWED"
            except OSError as exc:
                output["child_process"] = {"result": "OS_ERROR", "errno": exc.errno,
                                           "winerror": getattr(exc, "winerror", None)}
        elif args.mode == "sleep":
            time.sleep(30)
            output["sleep"] = "COMPLETED_WITHOUT_WATCHDOG"
        elif args.mode == "memory":
            import ctypes
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.VirtualAlloc.restype = ctypes.c_void_p
            kernel32.VirtualAlloc.argtypes = (ctypes.c_void_p, ctypes.c_size_t,
                                               ctypes.c_ulong, ctypes.c_ulong)
            kernel32.VirtualFree.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_ulong)
            address = kernel32.VirtualAlloc(None, 256 * 1024 * 1024, 0x1000 | 0x2000, 0x04)
            if address:
                kernel32.VirtualFree(address, 0, 0x8000)
                output["memory"] = "LIMIT_NOT_ENFORCED"
            else:
                output["memory"] = "ALLOCATION_DENIED"
                output["winerror"] = ctypes.get_last_error()
        print(json.dumps(output, sort_keys=True, separators=(",", ":")))
        return 0
    except Exception:
        return 92


if __name__ == "__main__":
    sys.exit(main())
