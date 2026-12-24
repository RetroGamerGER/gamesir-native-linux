#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Exercise PM resume and removal through the service using simulated USB."""
import subprocess

from project_paths import BUILD, PROJECT
from test_service_manager import Fake, device, service


def managed_session(pid, proof):
    # Start with the persistent binding established in the kernel fixture.
    target = device(pid="109c" if pid == "100a" else pid, driver="gs_native")
    host = Fake([target])
    manager = service.Manager(host, lambda: host.now)
    entry = service.Entry(target, "active", kernel_tokens=proof["tokens"], origin_pid=pid)
    manager.entries[target.port] = entry
    manager.remember(entry)
    manager.tick()
    return manager, host, entry


def check_resume(binary, pid, receiver_wait):
    run = subprocess.run([binary, pid, str(receiver_wait)], capture_output=True, text=True, timeout=15)
    assert run.returncode == 0, (pid, receiver_wait, run.stderr, run.stdout)
    status, rest = run.stdout.split("--- resume ---\n")
    resume, active = rest.split("--- active ---\n")
    proof = service.boot_proof(status)
    assert proof and proof["ready"] and proof == service.boot_proof(resume), run.stdout
    manager, host, entry = managed_session(pid, proof)
    for operation, output in (("info", status), ("resume", resume), ("info", active)):
        assert entry.operation == operation, (pid, receiver_wait, entry.phase, entry.error)
        assert host.jobs[-1]["kernel_tokens"] == proof["tokens"]
        host.complete(operation, output=output)
        manager.tick()
        manager.tick()
    assert entry.phase == "active" and not entry.error, (pid, receiver_wait, entry.error)
    assert [op for op, _ in host.calls] == ["info", "resume", "info"]


def check_disconnect(binary, pid, receiver_wait):
    run = subprocess.run([binary, pid, str(receiver_wait), "disconnect"],
                         capture_output=True, text=True, timeout=15)
    assert run.returncode == 1 and not run.stderr, (pid, receiver_wait, run.stderr, run.stdout)
    proof = service.boot_proof(run.stdout)
    assert proof and proof["ready"], run.stdout
    for gap in (False, True):
        manager, host, _ = managed_session(pid, proof)
        host.complete("info", rc=run.returncode, output=run.stdout)
        if gap:
            host.devices.clear()
            manager.tick()
        fresh = device(pid=pid, generation=3)
        host.devices[fresh.port] = fresh
        manager.tick()
        assert not manager.entries and not manager.leases
        manager.tick()
        assert manager.entries[fresh.port].device.token == fresh.token
        assert not manager.entries[fresh.port].kernel_tokens
        assert [op for op, _ in host.calls] == ["info", "claim", "info" if pid == "100a" else "bootstrap"]


def main():
    # The preceding test-startup steps generate both fixture headers in build/.
    binary = BUILD / "test-service-pm"
    subprocess.run(["clang", "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                    "-Wno-unused-parameter", "-fsanitize=address,undefined",
                    "-fno-sanitize-recover=all", "-I", BUILD, PROJECT / "tests/service_pm_fake.c",
                    *[PROJECT / "src" / f"gs_{name}.c" for name in ("protocol", "runtime", "startup", "sensor")],
                    "-o", binary], check=True, timeout=45)
    for pid in ("100a", "109c", "105e", "106b", "0924"):
        for receiver_wait in (0, 1):
            check_resume(binary, pid, receiver_wait)
            check_disconnect(binary, pid, receiver_wait)
    print("PASS: 10 two-cycle PM paths and 20 disconnect races through kernel, client and manager")


if __name__ == "__main__":
    main()
