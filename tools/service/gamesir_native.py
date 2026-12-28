#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Opt-in root supervisor. Importing this module never touches hardware.

All device activity is behind Host; Manager also runs with a synthetic backend.
Profile changes require a separate authenticated, snapshot-bound transaction.
No USB passthrough, module loading or speculative mode resets.
"""
import argparse
from collections import deque
from dataclasses import asdict, dataclass, field, replace
import errno
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import selectors
import signal
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import time

# Installed siblings, shared SDL policy and profile codecs in a source checkout.
sys.path.insert(0, str(Path(__file__).resolve().parent))
if (Path(__file__).resolve().parent.parent / 'sdl/input_pair_readiness.py').is_file():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'sdl'))
if Path(__file__).resolve().parent.parts[-2:] == ('tools', 'service'):
    sys.path.insert(1, str(Path(__file__).resolve().parent.parent / 'control_center'))
from g7_family import (EXPERIMENTAL_PIDS, NATIVE_PIDS, RECEIVER_PIDS, SAME_INSTANCE_PIDS,
                       START_PIDS, matches_experimental_receiver)
from input_pair_readiness import Action, Binding, PublicationGate
from input_readiness import ProcessedInputs, ReadinessError
from tmr_maintenance import Maintenance, TmrError

PORT = re.compile(r"[1-9][0-9]*-[1-9][0-9]*(?:\.[1-9][0-9]*)*")
UNMANAGED_PORT = 'Managed USB port occupied by an unsupported device'
BOOT_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
INFO = re.compile(r"pid=(" + "|".join(sorted(START_PIDS)) + r") state=(\d+) error=(-?\d+) OUT=([01]) session=([01])\b")
PAD = re.compile(r"\bpad=(\d+)\b")
BOOT = re.compile(r"^bootstrap state=(\d+) error=(-?\d+) failed_stage=(\d+) pad=([01]) imu=([01]) handover=([01]) port_token=(\d+) instance_token=(\d+)$", re.M)
RETURN_SECONDS = 30
XPAD_GRACE_SECONDS = 1  # Observe a spontaneous stock transition before touching IF0.
HANDOFF_SECONDS = 5
START_LIMIT = 3
START_WINDOW_SECONDS = 600
HEALTHY_RUN_SECONDS = 60
# Normal status cadence is 2 s, with a 3 s getter deadline. Longer gaps
# cannot establish continuously observed health, even if the next read passes.
HEALTHY_MAX_GAP_SECONDS = 6
JOB_SECONDS = {"bootstrap": 40, "boot-info": 3, "info": 3, "end": 5, "shutdown-end": 5, "resume": 10,
               "input-info": 3, "publish-input": 3}
READ_ONLY = frozenset(("info", "boot-info", "input-info"))
INPUT_READY_SECONDS = 10
FALLBACK_PIDS = SAME_INSTANCE_PIDS | {"100a"}
RETURN_RESOLUTIONS = (None, "physically_absent") + tuple(
    f"{kind}_{pid}_xpad" for kind in ("observed", "verified") for pid in FALLBACK_PIDS)


def input_status(output, tokens):
    lines = [line.removeprefix('input-publication ') for line in output.splitlines()
             if line.startswith('input-publication ')]
    if len(lines) != 1:
        raise Unsafe('Missing or ambiguous input publication status')
    value = json.loads(lines[0])
    if (type(value) is not dict or value.keys() != {'flags', 'port', 'instance', 'sensor', 'uniq', 'gyro', 'accel'} or
            any(type(value[k]) is not int for k in ('flags', 'port', 'instance', 'gyro', 'accel')) or
            not 0 <= value['flags'] <= 7 or [value['port'], value['instance']] != tokens or
            type(value['sensor']) is not str or not re.fullmatch(r'input[0-9]{1,10}', value['sensor']) or
            type(value['uniq']) is not str or not re.fullmatch(r'gsn-[0-9.:-]{1,100}', value['uniq']) or
            not 0 < value['gyro'] <= 1000000 or not 0 < value['accel'] <= 1000000 or
            not value['flags'] & 4):
        raise Unsafe('Invalid exact-instance six-axis publication status')
    return value
# Discovery never adopts a foreign or unexplained existing native binding.
# xpad is an optional previous owner, not a source of initialization or input.
START_OWNERS = (None, "xpad")
CLAIM_REASONS = ('service_start', 'new_boot', 'service_restart', 'resume', 'recover',
                 'replacement', 'discovery', 'unknown')
STATUS_BUSY_EXIT = 4  # C client: only a getter's open(EBUSY), never an ioctl failure.
DIAGNOSTIC_BYTES = 4096
RECENT_FAILURES = 8
OUTPUT_SCOPE = "supervisor-bounded combined stdout/stderr, not the complete original child stream"


def requires_tokens(operation, pid):
    return (operation in ('end', 'shutdown-end', 'resume', 'input-info', 'publish-input') or
            (operation == 'info' and pid in NATIVE_PIDS))


def bootstrap_diagnostic(rc, output, timed_out, source_instance):
    """Bounded reported diagnostics, never device identity/cleanup authority."""
    data = output.encode("utf-8", "replace")
    if len(data) > DIAGNOSTIC_BYTES:
        marker = "\n[... omitted ...]\n"
        half = (DIAGNOSTIC_BYTES - len(marker)) // 2
        excerpt = data[:half].decode("utf-8", "ignore") + marker + data[-half:].decode("utf-8", "ignore")
    else:
        excerpt = output
    status = None
    matches = list(BOOT.finditer(output))
    if len(matches) == 1:
        try:
            values = list(map(int, matches[0].groups()))
            if all(-(2**63) <= value < 2**64 for value in values):
                status = dict(zip(("state", "error", "failed_stage", "pad", "imu", "handover",
                                   "port_token", "instance_token"), values))
        except ValueError:
            pass
    return {"version": 1, "returncode": rc, "timed_out": timed_out,
            "source_instance": source_instance, "reported_kernel_status": status,
            "combined_output": excerpt, "output_bytes": len(data),
            "output_sha256": hashlib.sha256(data).hexdigest(),
            "output_scope": OUTPUT_SCOPE,
            "excerpt_truncated": len(data) > DIAGNOSTIC_BYTES}


def boot_proof(output):
    """Attest terminal runtime/failure or setup-complete pending ownership."""
    matches = list(BOOT.finditer(output))
    if len(matches) != 1:
        return None
    state, error, stage, pad, imu, handover, port, instance = map(int, matches[0].groups())
    if not (0 < port < 2**64 and 0 < instance < 2**64):
        return None
    # The USB core may bind the correlated instance directly; handover=0 does
    # not invalidate READY. Exact cross-FD kernel tokens are the ownership proof.
    if (state == 7 and error == 0 and imu) or (state == 8 and error < 0 and 4 <= stage <= 7):
        return {"tokens": [port, instance], "ready": state == 7}
    if state == 9 and error == 0 and stage == 0:
        return {"tokens": [port, instance], "ready": False, "waiting": True}
    if state == 8 and error < 0 and stage == 9:
        return {"tokens": [port, instance], "ready": False}
    return None


class Unsafe(RuntimeError):
    pass


def valid_kernel_tokens(tokens):
    return (type(tokens) is list and len(tokens) == 2 and
            all(type(value) is int and 0 < value < 2**64 for value in tokens))


class PortUnavailable(Unsafe):
    """The access check excluded this port without invalidating other ports."""


class AcquisitionUnchanged(Unsafe):
    """Pre-write acquisition refusal grants no ownership or cleanup authority."""


class AcquisitionAutoprobe(Unsafe):
    """Same exact free USB instance gained xpad before any acquisition write."""
    def __init__(self, current):
        super().__init__("Same-instance xpad autoprobe; full access recheck required")
        self.current = current


class StatusBusy(Unsafe):
    """A getter cannot acquire the exclusive control FD; no runtime fault."""


class UpgradeObserving(Unsafe):
    """Only passive status work is in flight; no upgrade has been accepted."""


class StatusChanged(Unsafe):
    """A passive getter's exact instance changed; never cleanup authority."""


class StatusUnavailable(Unsafe):
    """Incomplete observation metadata, not proven absence or runtime failure."""
    def __init__(self, message, *, global_scan=False):
        super().__init__(message)
        self.global_scan = global_scan


def checked_diagnostic(value):
    """Fail closed on corrupt new state fields; never stringify arbitrary data."""
    if type(value) is not dict:
        raise Unsafe("Invalid saved bootstrap diagnostic")
    if not value:  # Historical state, or no completed bootstrap yet.
        return {}
    expected = {"version", "returncode", "timed_out", "source_instance", "reported_kernel_status",
                "combined_output", "output_bytes", "output_sha256", "output_scope", "excerpt_truncated"}
    if (value.keys() != expected or type(value["version"]) is not int or value["version"] != 1 or
            type(value["returncode"]) is not int or not -(2**31) <= value["returncode"] < 2**31 or
            type(value["timed_out"]) is not bool or type(value["excerpt_truncated"]) is not bool or
            type(value["source_instance"]) is not str or not 0 < len(value["source_instance"].encode()) <= 4096 or
            type(value["combined_output"]) is not str or len(value["combined_output"].encode()) > DIAGNOSTIC_BYTES or
            type(value["output_bytes"]) is not int or not 0 <= value["output_bytes"] < 2**64 or
            type(value["output_sha256"]) is not str or not re.fullmatch(r"[0-9a-f]{64}", value["output_sha256"]) or
            value["output_scope"] != OUTPUT_SCOPE):
        raise Unsafe("Invalid or oversized saved bootstrap diagnostic")
    status = value["reported_kernel_status"]
    fields = {"state", "error", "failed_stage", "pad", "imu", "handover", "port_token", "instance_token"}
    if status is not None and (type(status) is not dict or status.keys() != fields or
                              any(type(v) is not int or not -(2**63) <= v < 2**64 for v in status.values())):
        raise Unsafe("Invalid saved bootstrap kernel diagnostic")
    return value


def checked_failures(value):
    if type(value) is not list or len(value) > RECENT_FAILURES:
        raise Unsafe("Invalid or oversized saved failure history")
    fields = {"port", "source_instance", "origin_pid", "message", "bootstrap_diagnostic", "resolution"}
    for item in value:
        if (type(item) is not dict or item.keys() != fields or
                type(item["port"]) is not str or len(item["port"]) > 63 or not PORT.fullmatch(item["port"]) or
                type(item["source_instance"]) is not str or not 0 < len(item["source_instance"].encode()) <= 4096 or
                type(item["origin_pid"]) is not str or item["origin_pid"] not in START_PIDS or
                type(item["message"]) is not str or len(item["message"].encode()) > 1024 or
                item["resolution"] not in RETURN_RESOLUTIONS):
            raise Unsafe("Invalid or oversized saved failure record")
        checked_diagnostic(item["bootstrap_diagnostic"])
    return value


class Scan(dict):
    """Complete enumeration with independently quarantined unsafe ports."""
    def __init__(self):
        super().__init__()
        self.errors = {}
        # A non-target is never a Device or a claim candidate, but it is
        # evidence against continuous absence on a previously managed port.
        self.unmanaged = set()


@dataclass(frozen=True)
class Device:
    port: str
    token: str
    parent: str
    pid: str
    bus: int
    address: int
    driver: str | None
    sysfs_inode: int = 0
    parent_inode: int = 0

    @property
    def interface(self):
        return self.port + ":1.0"

    @property
    def node(self):
        return "/dev/gsnative-" + self.interface


@dataclass
class Entry:
    device: Device
    phase: str
    job: object = None
    operation: str = ""
    deadline: float = 0
    next_check: float = 0
    resume_deadline: float = 0
    error: str = ""
    cancel_requested: bool = False
    timed_out: bool = False
    kernel_tokens: list = field(default_factory=list)
    candidate: Device | None = None
    after_attest: str = "failed"
    end_attempted: bool = False
    cleanup_attempted: bool = False
    status_conflict: str = ""
    status_conflicts: int = 0
    absent_after_read: bool = False
    origin_pid: str = "100a"
    bootstrap_started: bool = False
    end_succeeded: bool = False
    absent_since: float | None = None
    bootstrap_diagnostic: dict = field(default_factory=dict)
    pending_status: tuple | None = None
    publication_deadline: float = 0
    publication_attempted: bool = False
    publication_gate: object = None
    publication_meta: dict = field(default_factory=dict)
    publication_reason: str = ''
    publication_failure: str = ''
    acquisition_failure: str = ''
    healthy_since: float | None = None
    healthy_last: float | None = None
    # Diagnostics only. An older lease may not describe the initial owner.
    claim_reason: str = 'unknown'
    claim_driver: str = 'unknown'
    direct_timeout: bool = False
    # Local observations only. Never infer a new stop proof from a saved
    # error string, a bootstrap diagnostic or a previous daemon's timeout.
    return_phase: str = ''
    paused_timeout: tuple | None = None
    # Negative evidence only. A late reply from the ended kernel binding
    # must stay unusable even if recovery was cancelled or the daemon died.
    previous_instance: int = 0


class Manager:
    """Serialized policy; one nonblocking child operation per physical port.

    The backend must revalidate the instance, binding and foreign owners before
    every mutation. Parent identity includes the actual hub object lifetime.
    PID/address are never treated as an individual stable device identity.
    """
    def __init__(self, host, clock=time.monotonic):
        self.host, self.clock = host, clock
        self.profile_job = None  # Pinned by the profile worker until its FD closes.
        self.tmr = Maintenance(self, PortUnavailable)  # Inert until an explicit root request.
        saved = host.load()
        self.paused = bool(saved.get("paused", False))
        self.entries = {}
        self.attempted = set(saved.get("attempted", []))
        self.budgets = {p: deque(v) for p, v in saved.get("budgets", {}).items()}
        self.budget_boot = saved.get("boot_id")
        self.recent_failures = checked_failures(saved.get("recent_failures", []))
        self.observed = {}
        # Exact native instances saved after completed bootstrap can survive a
        # daemon restart. Never adopt an unexplained existing native binding.
        self.leases = saved.get("leases", {})
        self.stopping = False
        # These proofs never survive daemon restart or authorize a stock return.
        self.shutdown_target = None
        self.service_job = None
        self.direct_stop = None
        self.shutdown_proofs = {}
        self.shutdown_since = None
        self.blocked_at_stop = None
        self.hid_at_stop = None
        self.scan_error = ""
        self.port_errors = {}
        self.normal_since = None
        # A warm handoff is never authorized by a state file or a prior
        # daemon. Only a live root request may create this set of targets.
        self.upgrade_targets = None
        # Only an explicit pause in this process can authorize a write.
        # A saved receipt inhibits removal and can only be observed.
        self.pause_targets = {}
        self.paused_xpad = saved.get('paused_xpad', {})
        if type(self.paused_xpad) is not dict:
            raise Unsafe('Invalid xpad pause records')
        for port, receipt in self.paused_xpad.items():
            try:
                device = Device(**receipt['device'])
                origin = receipt['origin_pid']
                if (not self.paused or not self.budget_boot or port in self.leases
                        or not PORT.fullmatch(port) or device.port != port
                        or device.pid not in RECEIVER_PIDS or device.driver != 'xpad'
                        or device.token not in self.attempted or origin not in ('100a', device.pid)):
                    raise Unsafe('Invalid xpad pause identity')
            except (TypeError, KeyError) as error:
                raise Unsafe('Invalid xpad pause record') from error
            self.entries[port] = Entry(device, 'released', origin_pid=origin,
                                       end_attempted=True, end_succeeded=True, cleanup_attempted=True)
        # A manual reconnect is never inferred from a recovered lease.
        self.recovery = None
        self.upgrade_since = None
        self.discovery_deferred = set()
        # One-scan context for logging only. Never used to permit a claim.
        self.discovery_reason = 'service_start'
        self.restart_devices = {}
        # Display evidence only. A non-target returning here invalidates the
        # removal hint without affecting different, unrelated USB ports.
        self.absent_port = None
        self.restart_xpad = saved.get('restart_xpad')
        for port, record in self.leases.items():
            # Historical records contain only Device metadata. They have no
            # kernel attestation and must never authorize a new receiver END.
            if "device" not in record:
                continue
            # A historical 100a origin is never inferred for a direct-only PID.
            default_origin = "" if record["device"]["pid"] in SAME_INSTANCE_PIDS else "100a"
            entry = Entry(Device(**record["device"]), record["phase"],
                          error=record.get("error", ""),
                          kernel_tokens=record.get("kernel_tokens", []),
                          end_attempted=record.get("end_attempted", False),
                          cleanup_attempted=record.get("cleanup_attempted", False),
                          origin_pid=record.get("origin_pid", default_origin),
                          bootstrap_started=record.get("bootstrap_started", False),
                          end_succeeded=record.get("end_succeeded", False),
                          bootstrap_diagnostic=checked_diagnostic(record.get("bootstrap_diagnostic", {})))
            entry.publication_deadline = record.get('publication_deadline', 0)
            entry.publication_attempted = record.get('publication_attempted', False)
            entry.publication_failure = record.get('publication_failure', '')
            entry.acquisition_failure = record.get('acquisition_failure', '')
            if record.get('claim_reason') in CLAIM_REASONS:
                entry.claim_reason = record['claim_reason']
            if record.get('claim_driver') in ('free', 'xpad'):
                entry.claim_driver = record['claim_driver']
            entry.direct_timeout = record.get('direct_timeout') is True
            entry.previous_instance = record.get('previous_instance', 0)
            if (type(entry.previous_instance) is not int or not 0 <= entry.previous_instance < 2**64
                    or (entry.claim_reason == 'recover' and not entry.previous_instance)
                    or (entry.previous_instance and valid_kernel_tokens(entry.kernel_tokens)
                        and entry.kernel_tokens[1] == entry.previous_instance)):
                entry.phase = 'blocked'
                entry.error = 'Invalid recovery binding history'
            if (type(entry.publication_deadline) not in (int, float) or
                    not 0 <= entry.publication_deadline < 1e12 or
                    type(entry.publication_attempted) is not bool or
                    type(entry.publication_failure) is not str or
                    len(entry.publication_failure.encode()) > 1024 or
                    type(entry.acquisition_failure) is not str or
                    len(entry.acquisition_failure.encode()) > 1024):
                raise Unsafe('Invalid saved publication or acquisition state')
            if record.get("candidate"):
                entry.candidate = Device(**record["candidate"])
            entry.after_attest = record.get("after_attest", "failed")
            entry.deadline = record.get("deadline", 0)
            if (entry.origin_pid not in START_PIDS or
                    (entry.origin_pid in NATIVE_PIDS and entry.device.pid != entry.origin_pid) or
                    (entry.origin_pid == "100a" and entry.device.pid != "100a" and entry.device.pid not in RECEIVER_PIDS)):
                entry.phase = "blocked"
                entry.error = "Missing or invalid original PID; no cleanup authority"
            if entry.phase == "blocked":
                # Quarantine survives restart. A process conflict must not
                # turn into a new END merely because the daemon was restarted.
                pass
            elif entry.phase == 'restart_detached':
                # A verified detach conveys no permission to operate on an
                # existing binding. Validate the stored record here. The real
                # Host learns its boot ID only during the first successful scan.
                if (entry.device.pid not in RECEIVER_PIDS or entry.device.driver is not None
                        or entry.device.port != port or self.paused or entry.error or entry.candidate
                        or not self.budget_boot
                        or not valid_kernel_tokens(entry.kernel_tokens)
                        or entry.bootstrap_started is not True or entry.end_attempted is not True
                        or entry.end_succeeded is not True or entry.cleanup_attempted is not True):
                    entry.phase = 'blocked'
                    entry.error = 'Invalid service restart record'
            elif entry.device.pid in NATIVE_PIDS and entry.kernel_tokens:
                entry.candidate = entry.device
                entry.after_attest = ("returning" if entry.end_attempted else
                                     "receiver_wait" if entry.phase == 'receiver_wait' and not entry.error else
                                     "active" if entry.phase in ('active', 'input_check', 'awaiting_sensor', 'publishing_input')
                                     and not entry.error else "failed")
                entry.phase = "attesting"
            elif entry.candidate and entry.kernel_tokens:
                entry.phase = "attesting"
            elif entry.kernel_tokens and entry.phase == "locating":
                pass  # Same-boot monotonic deadline and old-FD proof persist.
            elif entry.origin_pid in NATIVE_PIDS and entry.bootstrap_started:
                # Same-instance direct startup can recover its terminal kernel
                # proof after client/daemon loss, but never initialize twice.
                entry.candidate = entry.device
                entry.after_attest = "failed"
                entry.phase = "attesting"
            elif entry.phase not in ("blocked", "released", "failed"):
                # A restarted passive/claim/bootstrap client is not a fresh
                # start grant. Recover its known 100a, never initialize twice.
                entry.phase = "failed"
                entry.error = "Supervisor restarted during operation; cleanup only"
            self.entries[port] = entry
        if self.paused:
            self.host.log('pause_restored', message=(
                'Saved pause restored. Automatic takeover stays disabled across reboots. '
                'Check gamesir-native status and USB bindings. Resume explicitly only '
                'after resolving any blocked return and if native play is wanted.'))

    def save(self, *, restart_xpad=None):
        state = {"paused": self.paused or self.recovery is not None, "leases": self.leases,
                 "recent_failures": self.recent_failures,
                 "attempted": sorted(self.attempted),
                 "budgets": {p: list(v) for p, v in self.budgets.items()},
                 "boot_id": getattr(self.host, "boot_id", None) or self.budget_boot}
        if restart_xpad is not None:
            state['restart_xpad'] = {'device': asdict(restart_xpad), 'at': self.clock()}
        if self.paused_xpad:
            state['paused_xpad'] = self.paused_xpad
        self.host.save(state)

    @property
    def inhibited(self):
        return self.paused or self.stopping

    def notice(self, kind, device, message):
        self.host.log(kind, port=device.port, message=message)

    def start(self, entry, operation, device=None):
        if entry.job is not None:
            raise Unsafe("Concurrent operation on one instance")
        target = device or entry.device
        guard = self.host.observe_guard if operation in READ_ONLY else self.host.guard
        guard(target)
        if operation in ("end", "shutdown-end"):
            if not valid_kernel_tokens(entry.kernel_tokens):
                raise Unsafe("No kernel ownership proof for END")
            entry.end_attempted = True
            self.remember(entry)  # A crash may not repeat an uncertain END.
        needs_tokens = requires_tokens(operation, target.pid)
        if operation == 'publish-input':
            if entry.publication_attempted:
                raise Unsafe('Input publication already attempted; no repeat')
            entry.publication_attempted = True
            self.remember(entry)
        entry.job = self.host.start(operation, target, entry.kernel_tokens if needs_tokens else None)
        entry.operation = operation
        entry.deadline = self.clock() + JOB_SECONDS[operation]
        entry.cancel_requested = False
        entry.timed_out = False

    def fail(self, entry, message, phase="failed"):
        self.reset_health(entry)
        if entry.phase in ('input_check', 'awaiting_sensor', 'publishing_input') and not entry.publication_failure:
            entry.publication_failure = message.encode('utf-8', 'replace')[:1024].decode('utf-8', 'ignore')
        entry.status_conflict = ""
        entry.status_conflicts = 0
        if entry.error == message and entry.phase in ("failed", "blocked"):
            if phase == "blocked" and entry.phase != "blocked":
                entry.phase = "blocked"
                self.remember(entry)
            return
        entry.error = message
        entry.phase = phase
        self.record_failure(entry)
        self.notice("failure", entry.device, message)
        if entry.device.port in self.leases:
            self.remember(entry)

    def record_failure(self, entry, resolution=None):
        """Retain the last eight failures even after verified cleanup/replug."""
        if not entry.error:
            return
        source = entry.bootstrap_diagnostic.get("source_instance", entry.device.token)
        record = {"port": entry.device.port, "source_instance": source,
                  "origin_pid": entry.origin_pid,
                  "message": (entry.publication_failure or entry.acquisition_failure or entry.error).encode("utf-8", "replace")[:1024].decode("utf-8", "ignore"),
                  "bootstrap_diagnostic": entry.bootstrap_diagnostic,
                  "resolution": resolution}
        self.recent_failures = [old for old in self.recent_failures
                                if old.get("source_instance") != source]
        self.recent_failures.append(record)
        self.recent_failures = self.recent_failures[-RECENT_FAILURES:]

    def defer_status(self, entry, message, *, absent_after_read=False):
        self.reset_health(entry)
        entry.absent_after_read = absent_after_read
        # These are bounded-frequency getter checks, never USB/start retries.
        # Preserve the active/waiting/attesting phase and all ownership proofs.
        if entry.status_conflict != message:
            self.notice("status_deferred", entry.device, message)
        entry.status_conflict = message
        entry.status_conflicts = min(entry.status_conflicts + 1, 5)
        entry.next_check = self.clock() + min(2 ** (entry.status_conflicts - 1), 10)

    def status_available(self, entry):
        if entry.status_conflict:
            self.notice("status_available", entry.device, "Exclusive native status access restored")
        entry.status_conflict = ""
        entry.status_conflicts = 0
        entry.absent_after_read = False

    def defer_observation(self, entry, message, *, global_scan=False):
        """Unknown metadata neither proves absence nor permits new mutations."""
        self.normal_since = None
        if global_scan:
            self.scan_error = str(message)
            for known in self.entries.values():
                known.absent_since = None
                self.reset_health(known)
        else:
            entry.absent_since = None
            self.reset_health(entry)
            self.port_errors[entry.device.port] = str(message)

    def merge_scan_errors(self, fresh):
        """Quarantine every newly uncertain port for the rest of this tick.

        A getter for A may discover unreadable metadata for B. B's earlier
        snapshot then cannot authorize discovery, cleanup or handoff. Pending
        jobs still drain their results and retain their original diagnostics.
        """
        errors = dict(getattr(fresh, "errors", {}))
        for port in getattr(fresh, 'unmanaged', ()):
            if port in self.entries or port in self.leases:
                errors.setdefault(port, UNMANAGED_PORT)
        self.port_errors.update(errors)
        if isinstance(self.observed, Scan):
            self.observed.errors.update(errors)
        for port in errors:
            if port in self.entries:
                self.entries[port].absent_since = None
                self.entries[port].paused_timeout = None
                self.reset_health(self.entries[port])
        if any(port in self.entries or port in self.leases for port in errors):
            self.normal_since = None

    def remember(self, entry):
        record = {
            "device": asdict(entry.device), "phase": entry.phase,
            "error": entry.error, "kernel_tokens": entry.kernel_tokens,
            "candidate": asdict(entry.candidate) if entry.candidate else None,
            "after_attest": entry.after_attest,
            "deadline": entry.deadline,
            "end_attempted": entry.end_attempted,
            "cleanup_attempted": entry.cleanup_attempted,
            "origin_pid": entry.origin_pid,
            "claim_reason": entry.claim_reason,
            "claim_driver": entry.claim_driver,
            "direct_timeout": entry.direct_timeout,
            "bootstrap_started": entry.bootstrap_started,
            "end_succeeded": entry.end_succeeded,
            "bootstrap_diagnostic": entry.bootstrap_diagnostic,
            "publication_deadline": entry.publication_deadline,
            "publication_attempted": entry.publication_attempted,
            "publication_failure": entry.publication_failure,
            "acquisition_failure": entry.acquisition_failure,
        }
        if entry.previous_instance:
            record['previous_instance'] = entry.previous_instance
        if self.leases.get(entry.device.port) == record:
            return
        self.leases[entry.device.port] = record
        self.save()

    def budget_available(self, port):
        now = self.clock()
        history = self.budgets.setdefault(port, deque())
        while history and history[0] <= now - START_WINDOW_SECONDS:
            history.popleft()
        return len(history) < START_LIMIT

    def start_retry_in(self, port):
        # Status is read-only. Expiration/discovery happens only on a tick.
        history = self.budgets.get(port, ())
        return (max(0, history[-START_LIMIT] + START_WINDOW_SECONDS - self.clock())
                if len(history) >= START_LIMIT else 0)

    @staticmethod
    def reset_health(entry):
        entry.healthy_since = entry.healthy_last = None

    def record_healthy_runtime(self, entry):
        """Forgive recent starts only after sustained, exact-instance status.

        READY alone, receiver standby and elapsed wall time are insufficient.
        These transient observations deliberately do not survive daemon restart.
        """
        if (entry.phase != 'active' or entry.error or self.inhibited or
                not entry.bootstrap_started or not entry.kernel_tokens or
                getattr(self.host, 'input_error', '')):
            self.reset_health(entry)
            return
        now = self.clock()
        if (entry.healthy_last is None or
                not 0 <= now - entry.healthy_last <= HEALTHY_MAX_GAP_SECONDS):
            entry.healthy_since = now
        entry.healthy_last = now
        history = self.budgets.get(entry.device.port)
        if history and now - entry.healthy_since >= HEALTHY_RUN_SECONDS:
            history.clear()
            self.save()  # Preserve attempts, ownership and failure history.
            self.notice('start_budget_recovered', entry.device,
                        '60 seconds of healthy native status; recent start budget cleared')

    def expire_cooldown(self, entry):
        port = entry.device.port
        # Only pre-acquisition rate limiting can expire automatically. Neither
        # elapsed time nor a matching error string grants recovery authority.
        if (port in self.leases or entry.error or entry.kernel_tokens or
                entry.bootstrap_started or entry.candidate is not None or
                entry.end_attempted or entry.cleanup_attempted):
            self.fail(entry, entry.error or
                      'Cooldown has ownership or fault state; manual attention required', 'blocked')
        elif not self.inhibited and self.budget_available(port):
            self.entries.pop(port)
            self.discovery_deferred.add(port)
            self.save()
            self.notice('start_cooldown_expired', entry.device,
                        'Start budget available; fresh discovery required')

    def begin_bootstrap(self, entry):
        if not self.budget_available(entry.device.port):
            entry.phase = "blocked"
            entry.error = "Three starts in 10 minutes; explicit resume required"
            self.remember(entry)
            return
        self.attempted.add(entry.device.token)
        self.budgets[entry.device.port].append(self.clock())
        entry.phase = "bootstrapping"
        entry.bootstrap_started = True
        self.remember(entry)  # Persist the attempt before issuing commands.
        self.start(entry, "bootstrap")

    def begin_upgrade(self):
        """Validate all owners before pausing or ending any session."""
        if self.upgrade_targets is not None:
            return  # Polling or a duplicate request cannot issue another END.
        jobs = [e.operation for e in self.entries.values() if e.job is not None]
        if self.stopping or self.tmr.runs or any(op not in READ_ONLY for op in jobs):
            raise Unsafe('Manager busy; finish calibration or pending operations before upgrading')
        if jobs:
            raise UpgradeObserving('Waiting for passive manager status checks')
        devices = self.host.scan()
        if self.scan_error or self.port_errors or getattr(devices, 'errors', {}):
            raise Unsafe('Incomplete device scan during upgrade')
        for port, device in devices.items():
            if port not in self.leases and (device.driver == 'gs_native' or
                    (device.pid in RECEIVER_PIDS and device.token in self.attempted)):
                raise Unsafe('Unconfirmed native binding or previous receiver release')
        targets = {}
        for port, record in self.leases.items():
            entry = self.entries.get(port)
            if (not entry or entry.device != devices.get(port) or
                    entry.device.driver != 'gs_native' or entry.error or entry.status_conflict or
                    entry.candidate or entry.end_attempted or entry.end_succeeded or entry.cleanup_attempted or
                    record.get('device') != asdict(entry.device) or
                    record.get('origin_pid') != entry.origin_pid):
                raise Unsafe('Unconfirmed manager ownership during upgrade')
            device = entry.device
            if entry.origin_pid != device.pid and not (entry.origin_pid == '100a' and device.pid in RECEIVER_PIDS):
                raise Unsafe('Inconsistent initial PID during upgrade')
            if device.pid == '100a':
                if entry.phase not in ('checking_start', 'waiting_input') or entry.bootstrap_started:
                    raise Unsafe('Unresolved 100a initialization')
            elif (device.pid not in NATIVE_PIDS or entry.phase not in ('active', 'receiver_wait') or
                  record.get('phase') != entry.phase or entry.bootstrap_started is not True or
                  record.get('bootstrap_started') is not True or not valid_kernel_tokens(entry.kernel_tokens) or
                  record.get('kernel_tokens') != entry.kernel_tokens):
                raise Unsafe('Unconfirmed native session during upgrade')
            self.host.guard(device)
            if device.pid in RECEIVER_PIDS:
                self.host.check_upgrade_support(device, entry.kernel_tokens)
                targets[port] = (device, tuple(entry.kernel_tokens))
        paused, self.paused = self.paused, True
        try:
            self.save()  # Persist inhibition before any END, including with no targets.
        except OSError:
            self.paused = paused
            raise
        self.upgrade_targets = targets
        self.scan_error = 'Upgrade verification pending'

    def begin_pause(self):
        """Snapshot healthy sessions before persisting a deliberate xpad pause."""
        if (self.paused or self.stopping or self.tmr.runs or self.scan_error or self.port_errors
                or not self.budget_boot or getattr(self.host, 'input_error', '')):
            raise Unsafe('Cannot start a new pause during recovery or uncertain ownership')
        devices = self.host.scan()
        if (getattr(devices, 'errors', {}) or devices != self.observed
                or self.budget_boot != self.host.boot_id or self.leases.keys() != self.entries.keys()
                or any(d.driver == 'gs_native' and p not in self.leases for p, d in devices.items())):
            raise Unsafe('Pause needs a complete, unchanged ownership scan')
        targets = {}
        for port, entry in self.entries.items():
            device, record = entry.device, self.leases[port]
            if (devices.get(port) != device or device.driver != 'gs_native'
                    or device.pid not in NATIVE_PIDS or entry.phase not in ('active', 'receiver_wait')
                    or (entry.job is not None and entry.operation not in READ_ONLY)
                    or entry.error or entry.status_conflict or entry.candidate or entry.cleanup_attempted
                    or entry.publication_failure or entry.acquisition_failure or entry.end_attempted
                    or entry.end_succeeded or not entry.bootstrap_started or not valid_kernel_tokens(entry.kernel_tokens)
                    or record.get('device') != asdict(device) or record.get('phase') != entry.phase
                    or record.get('origin_pid') != entry.origin_pid or record.get('end_attempted') is not False
                    or record.get('bootstrap_started') is not True or record.get('kernel_tokens') != entry.kernel_tokens
                    or not (entry.origin_pid == device.pid or
                            entry.origin_pid == '100a' and device.pid in RECEIVER_PIDS)):
                raise Unsafe('Pause needs an attested, healthy native session')
            # A running passive getter may still hold our own exclusive FD.
            # The normal start('end') gate checks again after it completes.
            if entry.job is None:
                self.host.guard(device)
            if device.pid in RECEIVER_PIDS:
                self.host.check_xpad_support(device, entry.kernel_tokens)
                targets[port] = (device, tuple(entry.kernel_tokens))
        self.paused = True
        try:
            self.save()
        except OSError:
            self.paused = False
            raise
        self.pause_targets = targets
        self.normal_since = None
        self.scan_error = 'Pause verification pending'

    def command(self, command):
        if self.profile_job and command != 'status':
            raise Unsafe('Finish controller settings before changing the session')
        if self.recovery is not None and command != 'status':
            raise Unsafe('Receiver recovery in progress')
        if (self.shutdown_target or self.service_job or self.hid_at_stop) and command != 'status':
            raise Unsafe('System shutdown in progress')
        if self.upgrade_targets is not None and command not in ('status', 'release-upgrade'):
            raise Unsafe('Upgrade in progress; wait for the new manager')
        if type(command) is dict:
            try:
                return self.tmr.request(command)
            except (TmrError, OSError, ValueError, AttributeError) as error:
                raise Unsafe(str(error)) from error
        if command == 'recover':
            self.begin_recovery()
        elif command == 'release-upgrade':
            if self.pause_targets or self.paused_xpad:
                raise Unsafe('Resolve the xpad pause before upgrading')
            self.begin_upgrade()
        elif command == 'pause':
            self.begin_pause()
        elif command == "release":
            if self.pause_targets or self.paused_xpad:
                raise Unsafe('Same-ID xpad pause is not a stock return. Verify 100a/xpad or physical absence.')
            self.paused = True
            self.save()  # Inhibit takeover before the first END/cancel.
            self.tmr.close()
            if self.tmr.runs:
                raise Unsafe('Calibration handle return unresolved; no END attempted')
            self.scan_error = "Release verification pending"
        elif command == "resume":
            if self.tmr.runs:
                raise Unsafe('Calibration maintenance is in progress')
            if any(e.job or e.phase == "returning" for e in self.entries.values()):
                raise Unsafe("Release/operation is still in progress")
            if any(port not in self.entries or self.entries[port].phase not in ("active", "receiver_wait")
                   for port in self.leases):
                raise Unsafe("Unresolved ownership/recovery; verify return before resuming")
            if self.paused_xpad:
                fresh = self.host.scan()
                if (not self.returned() or self.port_errors or getattr(fresh, 'errors', {})
                        or self.host.boot_id != self.budget_boot or fresh != self.observed
                        or any(not self.confirmed_xpad(p) for p in self.paused_xpad)):
                    raise Unsafe('Receiver changed after xpad pause')
            previous = (self.paused, self.pause_targets, self.paused_xpad, self.attempted, self.budgets)
            self.pause_targets, self.paused_xpad = {}, {}
            self.paused = False
            self.attempted, self.budgets = set(), {}
            try:
                self.save()
            except OSError:
                self.paused, self.pause_targets, self.paused_xpad, self.attempted, self.budgets = previous
                raise
            self.discovery_reason = 'resume'
            self.absent_port = None
            self.entries = {p: e for p, e in self.entries.items() if e.phase in ("active", "receiver_wait")}
        elif command != "status":
            raise Unsafe("Only status, pause, release, release-upgrade, resume and recover are accepted")
        return self.status()

    def status(self):
        return {"paused": self.paused, "scan_error": self.scan_error,
                "tmr": {"busy_ports": sorted(self.tmr.runs), "last": self.tmr.last},
                "input_readiness": {"enabled": getattr(self.host, 'readiness_enabled', False),
                                    "monitor_error": getattr(self.host, 'input_error', '')},
                "recent_failures": self.recent_failures,
                "port_errors": self.port_errors,
                "returned": self.returned(),
                # The management barrier also clears after stable absence.
                # Only a current 100a/xpad observation can report 'stock'.
                "return_state": desktop_status(self).get('return_state', ''),
                "upgrade_ready": self.upgrade_ready(),
                "return_scope": "managed ports only; uninstaller separately verifies all native bindings",
                "devices": {p: {"pid": e.device.pid, "phase": e.phase,
                                "origin_pid": e.origin_pid,
                                "claim_reason": e.claim_reason,
                                "claim_driver": e.claim_driver,
                                "end_confirmed": e.end_attempted is True and e.end_succeeded is True,
                                "xpad_confirmed": self.confirmed_xpad(p),
                                "error": e.error,
                                "busy": bool(e.job or self.profile_job and self.profile_job.device.port == p),
                                "present": None if self.scan_error or p in self.port_errors else p in self.observed,
                                "observed_pid": self.observed[p].pid if p in self.observed else None,
                                "observed_driver": self.observed[p].driver if p in self.observed else None,
                                "bootstrap_diagnostic": e.bootstrap_diagnostic,
                                "status_conflict": e.status_conflict,
                                "input_publication": e.publication_reason,
                                "input_publication_failure": e.publication_failure,
                                "acquisition_failure": e.acquisition_failure,
                                "start_retry_in": self.start_retry_in(p) if e.phase == 'cooldown' else 0,
                                "status_retry_in": max(0, e.next_check - self.clock())
                                if e.status_conflict else 0}
                            for p, e in self.entries.items()}}

    def begin_stop(self, signum):
        self.stopping = True
        if self.profile_job:
            self.profile_job.cancel.set()  # No wait in the supervisor or signal handler.
        if (signum != signal.SIGTERM or self.tmr.runs or self.upgrade_targets is not None
                or self.scan_error):
            return
        if self.port_errors:
            # Do not enable shutdown-end or a service detach on an uncertain
            # port. Only a separate, read-only replacement check is possible.
            proof = self.hid_replacement()
            if proof and (target := system_shutdown_target()):
                self.hid_at_stop = (target, proof, self.clock())
            return
        blocked = self.paused_return_timeout() if self.paused else None
        if self.paused and (not blocked or not self.unchanged_ended_receiver(blocked)):
            return
        self.shutdown_target = system_shutdown_target()
        if self.shutdown_target and not self.paused:
            blocked = self.blocked_replacement()
            # The first stop tick may be the first scan after a USB reset.
            self.hid_at_stop = (self.shutdown_target, None, self.clock())
        if not self.shutdown_target and len(self.leases) == 1:
            # Package updates can restart this service while the receiver
            # is waiting for the controller. Both stock-transition models
            # support the same exact, kernel-checked interface detach.
            owner = self.entries.get(next(iter(self.leases)))
            if owner and owner.device.pid in RECEIVER_PIDS:
                self.service_job = system_shutdown_target(service_only=True)
            elif (owner and owner.device.pid in SAME_INSTANCE_PIDS and not self.paused
                  and owner.origin_pid == owner.device.pid and self.entries.keys() == self.leases.keys()
                  and self.observed == {owner.device.port: owner.device}
                  and system_shutdown_target(service_only=True) == 'restart'):
                self.service_job = 'restart'
                if (self.healthy_stop(owner, owner.device) and not owner.publication_failure
                        and not owner.acquisition_failure and not getattr(self.host, 'input_error', '')
                        and self.budget_boot and self.budget_boot == getattr(self.host, 'boot_id', None)
                        and owner.device.token in self.attempted
                        and self.leases[owner.device.port].get('origin_pid') == owner.origin_pid):
                    self.direct_stop = (owner.device, tuple(owner.kernel_tokens))
        if blocked and (self.shutdown_target or self.service_job):
            self.blocked_at_stop = (blocked, self.clock(), self.paused)

    def can_shutdown_end(self, entry, current):
        # Restrict the alternative completion criterion to healthy, live
        # sessions. A failed operation or a recovery lease still needs stock.
        return current.pid in RECEIVER_PIDS and self.healthy_stop(entry, current)

    def healthy_stop(self, entry, current):
        permitted = self.shutdown_target or self.service_job
        return (bool(permitted) and self.stopping and not self.paused
                and self.upgrade_targets is None and not self.tmr.runs and not self.port_errors
                and current == entry.device and not entry.status_conflict and self.healthy_lease(entry))

    def healthy_lease(self, entry):
        current = entry.device
        record = self.leases[current.port]
        return (current.driver == 'gs_native'
                and entry.phase in ('active', 'receiver_wait') and not entry.error
                and not entry.candidate and not entry.cleanup_attempted
                and entry.bootstrap_started and not entry.end_attempted and not entry.end_succeeded
                and valid_kernel_tokens(entry.kernel_tokens)
                and record.get('device') == asdict(current) and record.get('phase') == entry.phase
                and record.get('kernel_tokens') == entry.kernel_tokens
                and record.get('bootstrap_started') is True and not record.get('end_attempted'))

    def hid_read_finished(self, entry):
        # A reaped getter can still be queued for a rescan of the old port.
        # Never discard a live child, busy result, mutation or failed read.
        if entry.cancel_requested or entry.timed_out:
            return False
        if entry.job is None:
            return not entry.status_conflict or entry.absent_after_read
        if entry.status_conflict or not entry.pending_status:
            return False
        rc, output = entry.pending_status
        if rc:
            return False
        if entry.operation == 'info' and entry.phase == 'active':
            return self.info_failure(entry, rc, output) is None
        proof = boot_proof(output)
        return (entry.operation == 'boot-info' and entry.phase == 'receiver_wait' and proof
                and proof['tokens'] == entry.kernel_tokens and (proof['ready'] or proof.get('waiting')))

    def hid_replacement(self):
        """Only a lost native instance, never evidence of return or permission to write."""
        if (not self.stopping or self.paused or self.tmr.runs or self.upgrade_targets is not None
                or self.recovery is not None or self.scan_error or self.observed or self.service_job
                or not self.budget_boot or self.budget_boot != self.host.boot_id
                or getattr(self.host, 'input_error', '') or len(self.leases) != 1
                or self.entries.keys() != self.leases.keys()):
            return None
        port, entry = next(iter(self.entries.items()))
        old = entry.device
        # For a 100a bootstrap the attempted token belongs to the source.
        # The resulting 109c lease was separately attested on the new FD.
        if (self.port_errors != {port: UNMANAGED_PORT} or port not in self.observed.unmanaged
                or old.port != port or old.pid != '109c' or entry.origin_pid not in ('100a', old.pid)
                or (entry.origin_pid == old.pid and old.token not in self.attempted)
                or not self.hid_read_finished(entry)
                or entry.acquisition_failure or entry.publication_failure or not self.healthy_lease(entry)
                or self.leases[port].get('origin_pid') != entry.origin_pid):
            return None
        try:
            stamp = self.host.hid_replacement(old)
        except (OSError, Unsafe, ValueError):
            return None
        if stamp:
            return old, tuple(entry.kernel_tokens), stamp

    def shutdown_hid_replaced(self):
        if not self.hid_at_stop:
            return False
        target, initial, since = self.hid_at_stop
        # During re-enumeration an empty scan can precede the HID for a
        # fraction of a second. Never bridge a gap after a positive sighting.
        if (not initial and not self.scan_error and not self.port_errors and not self.observed
                and len(self.leases) == 1 and self.clock() - since < HANDOFF_SECONDS):
            return False
        proof = self.hid_replacement()
        if not proof or (initial and proof != initial):
            self.hid_at_stop = None
            return False
        if not initial:
            self.hid_at_stop = (target, proof, self.clock())
            return False
        if self.clock() - since < 1:
            return False
        self.hid_at_stop = None
        if system_shutdown_target() != target:
            return False
        try:
            fresh = self.host.scan()
        except (OSError, Unsafe):
            return False
        old = proof[0]
        if (not isinstance(fresh, Scan) or fresh or fresh.errors or old.port not in fresh.unmanaged
                or self.hid_replacement() != proof):
            return False
        self.host.log('shutdown_hid_replaced', port=old.port, target=target,
                      message='Previous 109c instance gone. 0575/usbhid present. '
                              '100a/xpad return unconfirmed. Lease retained.')
        return True

    def shutdown_quiesced(self):
        """Verify a system stop or a scoped service detach without declaring stock return."""
        if (not (self.shutdown_target or self.service_job) or not self.stopping or self.paused or self.tmr.runs
                or self.upgrade_targets is not None or not self.leases
                or self.scan_error or self.port_errors or any(e.job is not None for e in self.entries.values())
                or not self.leases.keys() <= self.shutdown_proofs.keys()
                or not self.managed_returned(self.observed, quiesced=self.leases)):
            self.shutdown_since = None
            return False
        for port, record in self.leases.items():
            entry = self.entries.get(port)
            device, tokens = self.shutdown_proofs[port]
            if (not entry or entry.phase != 'returning' or entry.error or entry.cleanup_attempted
                    or not entry.end_attempted or not entry.end_succeeded or self.clock() >= entry.deadline
                    or self.observed.get(port) != device or entry.device != device
                    or entry.kernel_tokens != list(tokens) or record.get('device') != asdict(device)
                    or record.get('kernel_tokens') != list(tokens) or not record.get('end_succeeded')):
                self.shutdown_since = None
                return False
        # Allow a real 100a/xpad return to take precedence. Never rely on
        # the scan that preceded a child exit, or on a cancelled transaction.
        if self.shutdown_since is None:
            self.shutdown_since = self.clock()
        if self.clock() - self.shutdown_since < 1:
            return False
        if self.service_job:
            if len(self.leases) != 1 or system_shutdown_target(service_only=True) != self.service_job:
                self.service_job = None
                return False
        elif system_shutdown_target() != self.shutdown_target:
            self.shutdown_target = None
            return False
        try:
            for port in self.leases:
                self.host.guard(self.shutdown_proofs[port][0])
            fresh = self.host.scan()
        except (OSError, Unsafe):
            self.shutdown_since = None
            return False
        if getattr(fresh, 'errors', {}) or fresh != self.observed:
            self.shutdown_since = None
            return False
        if self.service_job:
            entry = self.entries[next(iter(self.leases))]
            if entry.device.pid not in RECEIVER_PIDS or self.clock() >= entry.deadline:
                return False
            try:
                # The kernel checks the exact IF0, END, stop result and both
                # tokens again under lock. A lost result cannot be replayed.
                free = self.detach_receiver(entry)
                entry.device = free
                entry.phase = 'restart_detached'
                self.remember(entry)
            except (OSError, Unsafe) as error:
                self.fail(entry, str(error), 'blocked')
                return False
            self.notice('service_detached', free,
                        f'{free.pid} interface free for restart. 100a/xpad return unconfirmed. Lease retained.')
            return True
        for port in self.leases:
            self.host.log('shutdown_quiesced', port=port, target=self.shutdown_target,
                          message=f'{self.entries[port].device.pid} session stopped. 100a/xpad return unconfirmed. Lease retained.')
        return True

    def blocked_replacement(self):
        """A previous END timed out and a different receiver instance is on xpad.

        There is no operation we can complete on this instance. Never use
        this observation as proof of return or permission to write to USB.
        """
        if (not self.shutdown_target or not self.stopping or self.paused or self.tmr.runs
                or self.upgrade_targets is not None or self.scan_error or self.port_errors
                or len(self.leases) != 1 or self.entries.keys() != self.leases.keys()
                or self.observed.keys() != self.leases.keys()):
            return None
        port, entry = next(iter(self.entries.items()))
        old, current = entry.device, self.observed[port]
        record = self.leases[port]
        if (entry.phase == 'blocked' and entry.job is None and entry.error
                and entry.end_attempted and entry.end_succeeded and not entry.cleanup_attempted
                and 0 < entry.deadline <= self.clock() and record.get('phase') == 'blocked'
                and record.get('device') == asdict(old) and record.get('end_succeeded') is True
                and old.driver == 'gs_native' and current.driver == 'xpad'
                and current.pid == old.pid and old.pid in RECEIVER_PIDS
                and current.parent == old.parent and current.token != old.token):
            return current

    def paused_return_timeout(self):
        """One earlier, expired manual return on the same ended receiver.

        This can shorten a later failed stop only. It never authorizes END,
        detach, resume, forgetting a lease or reporting a stock return.
        """
        return self.ended_receiver() if self.stopping else None

    def ended_receiver(self):
        """In-process proof shared by stop reporting and explicit recovery preflight."""
        if (not self.paused or self.tmr.runs or self.upgrade_targets is not None
                or self.scan_error or self.port_errors or not self.budget_boot
                or self.budget_boot != getattr(self.host, 'boot_id', None)
                or len(self.leases) != 1 or self.entries.keys() != self.leases.keys()
                or self.observed.keys() != self.leases.keys()):
            return None
        port, entry = next(iter(self.entries.items()))
        current, record = self.observed[port], self.leases[port]
        if (current == entry.device and current.port == port and current.pid in RECEIVER_PIDS
                and current.driver == 'gs_native' and entry.phase == 'blocked' and entry.error
                and entry.job is None and not entry.candidate and not entry.status_conflict
                and entry.bootstrap_started and entry.origin_pid in ('100a', current.pid)
                and not entry.cleanup_attempted and entry.end_attempted and entry.end_succeeded
                and valid_kernel_tokens(entry.kernel_tokens) and 0 < entry.deadline <= self.clock()
                and entry.paused_timeout == (current, tuple(entry.kernel_tokens), entry.deadline)
                and record.get('device') == asdict(current) and record.get('phase') == 'blocked'
                and record.get('origin_pid') == entry.origin_pid and record.get('bootstrap_started') is True
                and record.get('end_succeeded') is True and record.get('end_attempted') is True
                and record.get('cleanup_attempted') is False and record.get('deadline') == entry.deadline
                and record.get('kernel_tokens') == entry.kernel_tokens and record.get('error') == entry.error):
            return current

    def recovery_candidate(self):
        """Advisory only. Never detach based on a status response or saved state."""
        if (self.stopping or self.shutdown_target or self.service_job or self.recovery is not None
                or getattr(self.host, 'input_error', '')):
            return None
        device = self.ended_receiver()
        if device and not self.start_retry_in(device.port):
            entry = self.entries[device.port]
            if (entry.return_phase in ('active', 'receiver_wait') and not entry.cancel_requested
                    and not entry.timed_out and not entry.publication_failure and not entry.acquisition_failure):
                return device

    def begin_recovery(self):
        """One explicit, exact-instance native reconnect. No second END or stock claim."""
        device = self.recovery_candidate()
        if not device:
            raise Unsafe('No eligible live receiver timeout')
        port = device.port
        previous = self.entries[port]
        saved = self.host.load()
        if (saved.get('paused') is not True or saved.get('boot_id') != self.budget_boot
                or saved.get('leases') != self.leases or not self.budget_available(port)):
            raise Unsafe('Receiver recovery state changed')
        # Consume this live proof before any write. The kernel checks END,
        # closed FDs, no active output and both exact tokens independently.
        previous.paused_timeout = None
        self.host.check_recovery_support(device, previous.kernel_tokens)
        if not self.unchanged_ended_receiver(device):
            raise Unsafe('Receiver identity, owner or handles changed before recovery')
        free = self.detach_receiver(previous)  # Persists cleanup_attempted first.
        self.host.guard(free)
        fresh = self.host.scan()
        if (getattr(fresh, 'errors', {}) or fresh != {port: free} or self.host.boot_id != self.budget_boot
                or not self.budget_available(port)):
            raise Unsafe('Receiver not uniquely free after recovery detach')
        # Keep the old blocked record through the claim. Even a crash after a
        # partial claim cannot grant a retry or forget this physical instance.
        self.host.log('claim_start', port=port, origin_pid=device.pid, claim_reason='recover', claim_driver='free')
        self.host.claim(free)
        fresh = self.host.scan()
        if (getattr(fresh, 'errors', {}) or fresh != {port: device} or self.host.boot_id != self.budget_boot):
            raise Unsafe('Receiver not verified after recovery claim')
        self.observed = fresh
        entry = self.entries[port] = Entry(device, 'checking_start', origin_pid=device.pid,
                                           claim_reason='recover', claim_driver='free',
                                           previous_instance=previous.kernel_tokens[1])
        self.recovery = (device, self.clock() + 60)
        self.normal_since = None
        try:
            self.host.log('claim_verified', port=port, origin_pid=device.pid,
                          claim_reason='recover', claim_driver='free')
            self.begin_bootstrap(entry)
            if entry.job is None:
                raise Unsafe('Receiver recovery did not start')
        except (OSError, Unsafe, subprocess.SubprocessError) as error:
            self.recovery = None
            self.fail(entry, str(error), 'blocked')
            raise Unsafe('Receiver remains paused after recovery error') from error
        # Persistent pause stays set until a new boot-info proof and (where
        # enabled) successful input publication. No other discovery meanwhile.
        self.paused = False

    def check_recovery(self):
        device, deadline = self.recovery
        entry = self.entries.get(device.port)
        if (self.stopping or self.clock() >= deadline or self.scan_error or self.port_errors
                or self.host.boot_id != self.budget_boot or getattr(self.host, 'input_error', '')
                or self.observed != {device.port: device} or not entry or entry.device != device
                or entry.error or entry.status_conflict or entry.claim_reason != 'recover'
                or entry.phase in ('blocked', 'failed', 'ending', 'returning')
                or entry.kernel_tokens and entry.kernel_tokens[1] == entry.previous_instance):
            self.paused = True
            self.recovery = None
            self.save()
            self.notice('recovery_failed', device, 'Native reconnect unverified; management paused')
        elif (entry.phase in ('active', 'receiver_wait') and entry.job is None
              and valid_kernel_tokens(entry.kernel_tokens)):
            self.recovery = None
            try:
                self.save()
            except OSError:
                self.paused = True
                raise
            self.notice('recovered', device, 'New native session verified; no stock return claimed')

    def unchanged_ended_receiver(self, device):
        """At both ends of the observation window reject foreign handles and scan races."""
        try:
            self.host.guard(device)
            fresh = self.host.scan()
        except (OSError, Unsafe):
            return False
        return not getattr(fresh, 'errors', {}) and fresh == self.observed

    def finish_direct_restart(self):
        """Pass one verified same-instance return to the next daemon's first scan."""
        proof, self.direct_stop = self.direct_stop, None
        if not proof:
            return
        device, tokens = proof
        entry = self.entries.get(device.port)
        if (device.driver == 'xpad' and self.stopping and not self.paused and not self.tmr.runs
                and self.upgrade_targets is None and not self.shutdown_target and self.service_job == 'restart'
                and self.budget_boot and self.budget_boot == getattr(self.host, 'boot_id', None)
                and not self.start_retry_in(device.port) and not self.port_errors
                and not getattr(self.host, 'input_error', '') and entry and entry.device == device
                and entry.phase == 'released' and not entry.error and not entry.status_conflict
                and entry.end_attempted and entry.end_succeeded and entry.cleanup_attempted
                and entry.kernel_tokens == list(tokens) and self.observed == {device.port: device}
                and system_shutdown_target(service_only=True) == 'restart'
                and self.unchanged_ended_receiver(device)):
            self.save(restart_xpad=device)

    def stop_result(self, deadline):
        if self.returned():
            self.finish_direct_restart()
            return 0
        if self.upgrade_ready() or self.shutdown_quiesced() or self.shutdown_hid_replaced():
            return 0
        if self.blocked_at_stop:
            observed, since, paused = self.blocked_at_stop
            if observed != (self.paused_return_timeout() if paused else self.blocked_replacement()):
                self.blocked_at_stop = None
            elif self.clock() - since >= 1:
                self.blocked_at_stop = None
                expected = self.shutdown_target or self.service_job
                if (expected and system_shutdown_target(service_only=bool(self.service_job)) == expected
                        and (not paused or self.unchanged_ended_receiver(observed))):
                    if paused:
                        self.notice('stop_blocked', observed,
                                    f'Paused return already timed out. Same {observed.pid}/gs_native '
                                    'after END. Lease retained. Check USB ID and interface 0.')
                    else:
                        self.notice('shutdown_blocked', observed,
                                    'Earlier return unresolved. Different xpad instance. Lease retained.')
                    return 1
        if self.clock() > deadline:
            self.host.log('stop_timeout', scan_failed=bool(self.scan_error),
                          uncertain_ports=sorted(self.port_errors), pending_leases=len(self.leases))
            return 1
        return None

    def confirmed_xpad(self, port):
        entry = self.entries.get(port)
        if (not self.paused or self.scan_error or self.port_errors or not entry
                or entry.phase != 'released' or port in self.leases or entry.error
                or entry.status_conflict or not entry.end_attempted or not entry.end_succeeded
                or not entry.cleanup_attempted or entry.device.driver != 'xpad'
                or self.observed.get(port) != entry.device):
            return False
        if entry.device.pid in SAME_INSTANCE_PIDS:
            return entry.origin_pid == entry.device.pid
        return (entry.device.pid in RECEIVER_PIDS and self.paused_xpad.get(port) ==
                {'device': asdict(entry.device), 'origin_pid': entry.origin_pid})

    def returned(self):
        if (not self.inhibited or self.scan_error or self.leases or
                any(e.job for e in self.entries.values())):
            return False
        return (self.normal_since is not None and self.clock() - self.normal_since >= 1 and
                self.managed_returned(self.observed))

    def upgrade_ready(self):
        return (self.paused and self.upgrade_since is not None and
                self.clock() - self.upgrade_since >= 1 and
                not self.scan_error and self.upgrade_verified(self.observed))

    def upgrade_verified(self, devices):
        if (self.upgrade_targets is None or self.leases or self.port_errors or
                any(e.job is not None for e in self.entries.values()) or
                any(d.driver == 'gs_native' for d in devices.values())):
            return False
        for port, (original, _) in self.upgrade_targets.items():
            entry = self.entries.get(port)
            if (not entry or entry.phase != 'upgrade_released' or
                    devices.get(port) != replace(original, driver=None)):
                return False
        return self.managed_returned(devices, upgrade=True)

    def managed_returned(self, devices, *, upgrade=False, quiesced=()):
        # Deadband on another, never-managed dongle is outside our return scope.
        # An unexpected replacement on one of our ports remains fail-closed.
        # A daemon restart drops the transient handoff proof. A still-present
        # attempted receiver is not stock return, even without an outstanding lease.
        if any(d.pid in RECEIVER_PIDS and d.token in self.attempted and p not in self.entries
               for p, d in devices.items()):
            return False
        for port in self.entries.keys() | self.leases.keys():
            if port in quiesced:
                continue  # Shutdown-only proof, never passed by returned() or upgrade_verified().
            if upgrade and port in self.upgrade_targets:
                continue  # Separately verified free receiver, never a normal return.
            if port in self.port_errors:
                return False
            current = devices.get(port)
            if current is None and port in self.leases:
                # Stable absence must clear the recovery record before a
                # removal client is told that return has been verified.
                return False
            origin = self.entries[port].origin_pid if port in self.entries else "100a"
            if port in self.paused_xpad:
                # This proof grants a pause only. A missing IF0 still needs
                # the continuous absence window, and upgrades need their own proof.
                if upgrade or not self.confirmed_xpad(port) or current != self.entries[port].device:
                    return False
                continue
            # A driver name alone cannot complete a stock return.
            fallback = "100a" if origin in RECEIVER_PIDS else origin
            if current and (current.pid != fallback or current.driver != "xpad"):
                return False
        return True

    def locate_handoff(self, entry, devices):
        """A completed child may race the preceding scan. Never lose its proof."""
        current = devices.get(entry.device.port)
        expected_instance = (current and
            ((entry.origin_pid in NATIVE_PIDS and current.pid == entry.origin_pid and current.token == entry.device.token) or
             (entry.origin_pid == "100a" and current.pid in RECEIVER_PIDS and current.token != entry.device.token)))
        if (entry.device.port not in self.port_errors and
                entry.device.port not in getattr(devices, "errors", {}) and expected_instance and
                current.driver == "gs_native" and current.parent == entry.device.parent):
            entry.candidate = current
            entry.phase = "attesting"
            self.remember(entry)
            self.start(entry, "boot-info", current)
        elif self.clock() >= entry.deadline:
            self.fail(entry, "Attested bootstrap finished but candidate not validated; manual attention required", "blocked")
            self.remember(entry)

    def retire_obsolete_status(self, entry, current, *, completed_read=False):
        """Retire only an old healthy session, never act on its replacement.

        A getter can finish after a normal radio reconnect has produced a new
        free or xpad-owned device of the same family. It must pass ordinary
        discovery and its start budget. Old tokens grant no authority on it.
        Faulted sessions, bootstrap handoffs and changed hubs stay fail-closed.
        """
        family = (("100a", entry.device.pid) if entry.device.pid in RECEIVER_PIDS
                  else (entry.device.pid,))
        if (entry.phase not in ("active", "receiver_wait") or entry.error or entry.timed_out or
                entry.device.pid not in NATIVE_PIDS or entry.origin_pid not in family or
                entry.end_attempted or entry.cleanup_attempted or len(entry.kernel_tokens) != 2):
            return False
        if current is None:
            # Keep the lease and reapply the same family/owner checks if a
            # replacement appears before continuous absence retires the entry.
            self.defer_status(entry, "Device absent during status access",
                              absent_after_read=completed_read and not entry.status_conflict)
            return True
        if (current.port != entry.device.port or current.token == entry.device.token or
                current.parent != entry.device.parent or current.pid not in family or
                current.driver not in START_OWNERS):
            return False
        self.notice("session_replaced", entry.device,
                    "Obsolete passive status discarded; replacement requires fresh discovery")
        self.leases.pop(entry.device.port, None)
        self.entries.pop(entry.device.port, None)
        # The tick's first snapshot may already be obsolete too. Discovery
        # must enumerate again rather than claiming that earlier replacement.
        self.discovery_deferred.add(entry.device.port)
        self.save()
        return True

    def info_failure(self, entry, rc, output):
        """Record a completed getter failure before any uncertain rescan.

        A fault report concerns its pinned old FD, even if enumeration is now
        incomplete. Persist it immediately so restart cannot erase the primary
        failure. This grants no permission to operate on a replacement.
        """
        if entry.timed_out:
            return "Native status client exceeded deadline"
        if rc == STATUS_BUSY_EXIT:
            return None
        match = INFO.search(output)
        if not match or match[1] != entry.device.pid:
            return "Unrecognized native status"
        state, error, enabled, session = map(int, match.group(2, 3, 4, 5))
        if entry.device.pid == "100a":
            if rc or error or state != 1 or enabled or session or not PAD.search(output):
                return "Invalid passive 100a status"
        elif rc == 1 and state == 4 and error == -errno.ENODEV and enabled and not session:
            # The USB binding can disappear between the two getters on a
            # pinned FD. Only a proven handoff may await the fresh scan below.
            # A still-present instance remains a fault in poll_job().
            lines = output.splitlines()
            status = BOOT.fullmatch(lines[0]) if len(lines) == 2 and INFO.match(lines[1]) else None
            proof = boot_proof(lines[0]) if status else None
            if (entry.phase != "active" or entry.error or entry.end_attempted or entry.cleanup_attempted or
                    not proof or not proof["ready"] or status[3] != "0" or proof["tokens"] != entry.kernel_tokens):
                return "Native runtime fault; END and verified return only"
        elif state == 3:
            # Only a clean PM pause is resumable. Shutdown and real transport
            # failures retain their nonzero error in the kernel status.
            if (rc or error or not enabled or session or entry.phase != "active" or
                    entry.error or entry.end_attempted or entry.cleanup_attempted or
                    len(entry.kernel_tokens) != 2):
                return "Native runtime fault; END and verified return only"
        elif rc or error or state != 1 or not enabled or not session:
            return "Native runtime fault; END and verified return only"
        return None

    def poll_job(self, entry, devices):
        result = entry.pending_status if entry.pending_status is not None else self.host.poll(entry.job)
        if result is None:
            if self.clock() >= entry.deadline and not entry.cancel_requested:
                self.host.cancel(entry.job)
                entry.cancel_requested = True
                entry.timed_out = True
                self.fail(entry, "Client deadline; cancellation requested, no retry")
            return
        operation = entry.operation
        rc, output = result
        current = devices.get(entry.device.port)
        if operation == 'publish-input' and (entry.timed_out or rc):
            # Preserve the completed mutation's first result even if the next
            # metadata scan is incomplete. Never reissue an uncertain publish.
            entry.job, entry.operation, entry.pending_status = None, '', None
            excerpt = output.encode('utf-8', 'replace')[-700:].decode('utf-8', 'ignore')
            self.fail(entry, f'Input publication failed: rc={rc} timeout={entry.timed_out}; ' + excerpt)
            return
        if operation in READ_ONLY or operation == 'publish-input':
            # The process may complete after the tick's initial enumeration.
            # Its passive result never authorizes action on a replacement.
            if entry.pending_status is None and rc == STATUS_BUSY_EXIT and self.clock() >= entry.deadline:
                entry.timed_out = True
            if operation == "info":
                failure = self.info_failure(entry, rc, output)
                if failure:
                    entry.job, entry.operation, entry.pending_status = None, "", None
                    self.fail(entry, failure)
                    return
            if operation == 'boot-info' and entry.phase == 'receiver_wait' and rc and rc != STATUS_BUSY_EXIT:
                # Preserve this pinned old FD's result even across incomplete
                # metadata or an independently enumerated replacement.
                entry.bootstrap_diagnostic = bootstrap_diagnostic(rc, output, entry.timed_out, entry.device.token)
                self.remember(entry)
            try:
                fresh = self.host.scan()
            except (OSError, Unsafe) as error:
                entry.pending_status = result
                self.defer_observation(entry, error, global_scan=True)
                return
            self.merge_scan_errors(fresh)
            if entry.device.port in self.port_errors:
                entry.pending_status = result
                self.defer_observation(entry, self.port_errors[entry.device.port])
                return
            current = fresh.get(entry.device.port)
        entry.job, entry.operation, entry.pending_status = None, "", None
        if operation == 'boot-info' and entry.phase == 'receiver_wait' and current != entry.device:
            old_proof = boot_proof(output)
            status = bootstrap_diagnostic(rc, output, entry.timed_out, entry.device.token)['reported_kernel_status'] or {}
            removed_wait = (rc == 1 and status.get('state') == 8 and
                            status.get('error') == -errno.ENODEV and status.get('failed_stage') == 9)
            if (old_proof and old_proof['tokens'] == entry.kernel_tokens and
                    ((not rc and (old_proof.get('waiting') or old_proof['ready'])) or removed_wait) and
                    not entry.timed_out and self.retire_obsolete_status(entry, current, completed_read=not rc)):
                if removed_wait:
                    self.host.log('receiver_removed', port=entry.device.port,
                                  diagnostic=entry.bootstrap_diagnostic)
                return
        if operation in READ_ONLY and not entry.timed_out and rc == STATUS_BUSY_EXIT:
            expected = entry.candidate if operation == "boot-info" and entry.phase != 'receiver_wait' else entry.device
            if not expected or current != expected or current.driver != "gs_native":
                if ((operation != "info" and not (operation == 'boot-info' and entry.phase == 'receiver_wait')) or
                        not self.retire_obsolete_status(entry, current)):
                    self.fail(entry, "Device changed during deferred status access", "blocked")
            else:
                self.defer_status(entry, "Native control FD busy; status deferred")
            return
        if operation == "bootstrap":
            entry.bootstrap_diagnostic = bootstrap_diagnostic(rc, output, entry.timed_out, entry.device.token)
            self.host.log("bootstrap_result", port=entry.device.port, origin_pid=entry.origin_pid,
                          diagnostic=entry.bootstrap_diagnostic)
            self.remember(entry)
            proof = boot_proof(output)
            if entry.previous_instance and (not proof or proof['tokens'][1] == entry.previous_instance):
                self.fail(entry, 'No fresh kernel instance proof after recovery', 'blocked')
                return
            if not proof:
                if entry.origin_pid in NATIVE_PIDS and current == entry.device:
                    # Direct startup cannot move to a replacement. Recover only
                    # this claimed instance's terminal proof; absent/early proof
                    # blocks cleanup rather than guessing whether output began.
                    entry.candidate = current
                    entry.after_attest = "failed"
                    entry.phase = "attesting"
                    entry.error = "Direct bootstrap result missing; recovering cleanup proof only"
                    self.record_failure(entry)
                    self.remember(entry)
                    if entry.device.port not in self.port_errors:
                        self.start(entry, "boot-info", current)
                else:
                    self.fail(entry, "Bootstrap incomplete; no second bootstrap on this instance")
                return
            # A failed initialization can already own the replacement device.
            # The old FD's token record alone is insufficient: compare it to
            # GET_BOOT_STATUS on the independently validated new instance.
            entry.kernel_tokens = proof["tokens"]
            entry.after_attest = ("active" if proof["ready"] and not rc and
                                  "Native startup completed." in output and not entry.timed_out else
                                  "receiver_wait" if proof.get('waiting') and not rc and
                                  "Native receiver waiting." in output and not entry.timed_out else "failed")
            entry.phase = "locating"
            entry.deadline = self.clock() + HANDOFF_SECONDS
            if entry.after_attest == "failed":
                entry.error = "Bootstrap failed after native handoff; cleanup only"
                self.record_failure(entry)
            self.remember(entry)
            try:
                fresh = self.host.scan()
            except (OSError, Unsafe) as error:
                self.defer_observation(entry, error, global_scan=True)
                return  # Keep the proof; bounded locating continues next tick.
            self.merge_scan_errors(fresh)
            self.locate_handoff(entry, fresh)
        elif operation == "boot-info":
            proof = boot_proof(output)
            polling_receiver = entry.phase == 'receiver_wait'
            expected = entry.device if polling_receiver else entry.candidate
            recovering_direct = (entry.origin_pid in NATIVE_PIDS and entry.bootstrap_started and
                                 not entry.kernel_tokens and entry.candidate == entry.device and
                                 entry.after_attest == "failed")
            if (entry.timed_out or rc not in (0, 1) or not proof or
                    proof['tokens'][1] == entry.previous_instance or
                    (self.recovery is not None and rc != 0) or
                    (not recovering_direct and proof["tokens"] != entry.kernel_tokens) or not expected or
                    current != expected or current.driver != "gs_native"):
                entry.candidate = None
                self.fail(entry, "Native handoff token mismatch or unavailable; manual attention required", "blocked")
                self.remember(entry)
                return
            self.status_available(entry)
            entry.kernel_tokens = proof["tokens"]
            entry.device = current
            entry.candidate = None
            entry.phase = entry.after_attest
            if entry.after_attest == 'receiver_wait':
                if proof['ready'] and not rc:
                    entry.phase = 'active'
                    entry.after_attest = 'active'
                elif proof.get('waiting') and not rc:
                    entry.phase = 'receiver_wait'
                else:
                    entry.bootstrap_diagnostic = bootstrap_diagnostic(rc, output, entry.timed_out, entry.device.token)
                    self.fail(entry, 'Kernel receiver wait failed; original status retained, cleanup only')
            if entry.phase == "active" and not proof["ready"]:
                entry.phase = "failed"
                entry.error = "Attested native instance is faulted; cleanup only"
                self.record_failure(entry)
            if entry.end_attempted:
                entry.phase = "returning"
                entry.deadline = self.clock() + RETURN_SECONDS
            entry.next_check = self.clock() + (2 if entry.phase == 'receiver_wait' else 0)
            self.remember(entry)
            if entry.phase == "active" and not self.inhibited:
                if (getattr(self.host, 'readiness_enabled', False) and
                        current.pid in NATIVE_PIDS and
                        (current.pid != '105e' or getattr(self.host, 'readiness_105e_enabled', False))):
                    entry.phase = 'input_check'
                    if not entry.publication_deadline:
                        entry.publication_deadline = self.clock() + INPUT_READY_SECONDS
                    self.remember(entry)
                    self.start(entry, 'input-info')
                else:
                    self.notice("ready", current, "Persistent native runtime; IMU scale remains experimental")
        elif operation in ('input-info', 'publish-input'):
            if entry.timed_out or rc or current != entry.device or current.driver != 'gs_native':
                excerpt = output.encode('utf-8','replace')[-700:].decode('utf-8','ignore')
                self.fail(entry, f'Input publication {operation} failed: rc={rc} timeout={entry.timed_out}; '
                          + excerpt if current == entry.device else 'Input publication exact instance changed')
                return
            try:
                meta = input_status(output, entry.kernel_tokens)
                binding = self.host.input_binding(current, meta)
                if meta['flags'] & 2:
                    entry.phase = 'active'
                    entry.publication_reason = 'Exact input publication confirmed'
                    entry.next_check = self.clock()
                    self.remember(entry)
                    self.notice('ready', current, entry.publication_reason)
                elif operation == 'publish-input' or entry.publication_attempted:
                    self.fail(entry, 'Uncertain input publication; cleanup only, no repeat')
                elif meta['flags'] != 5:
                    self.fail(entry, 'Expected an unpublished deferred sensor pair')
                else:
                    if not entry.publication_deadline:
                        entry.publication_deadline = self.clock() + INPUT_READY_SECONDS
                    entry.publication_meta = meta
                    entry.publication_gate = PublicationGate(binding,
                        entry.publication_deadline - INPUT_READY_SECONDS, INPUT_READY_SECONDS)
                    entry.phase = 'awaiting_sensor'
                    self.remember(entry)
            except (ValueError, ReadinessError, Unsafe) as error:
                self.fail(entry, 'Input publication metadata: ' + str(error))
        elif operation == "info":
            if entry.timed_out:
                self.fail(entry, "Native status client exceeded deadline")
                return
            if current != entry.device or current.driver != "gs_native":
                if not self.retire_obsolete_status(entry, current, completed_read=not rc):
                    self.fail(entry, "Device changed during native status access", "blocked")
                return
            match = INFO.search(output)
            if not match or match[1] != entry.device.pid:
                self.fail(entry, "Unrecognized native status")
                return
            state, error, enabled, session = map(int, match.group(2, 3, 4, 5))
            if entry.device.pid == "100a":
                pad = PAD.search(output)
                if rc or error or state != 1 or enabled or session or not pad:
                    self.fail(entry, "Invalid passive 100a status")
                elif not self.inhibited:
                    self.status_available(entry)
                    # Exact acquisition plus valid passive runtime state is
                    # the gate. A stationary controller need not send a button
                    # report before the captured bootstrap can initialize it.
                    self.begin_bootstrap(entry)
                else:
                    self.status_available(entry)
                    entry.phase = "checking_start"
                    entry.next_check = self.clock() + 1
                return
            if state == 3:
                self.reset_health(entry)
                self.status_available(entry)
                if self.inhibited:
                    return  # The next tick performs the requested return.
                entry.phase = "resuming"
                entry.resume_deadline = self.clock() + 15
                entry.next_check = self.clock()
            elif rc or error or state != 1 or not enabled or not session:
                self.fail(entry, "Native runtime fault; END and verified return only")
            else:
                self.status_available(entry)
                entry.next_check = self.clock() + 2
                self.record_healthy_runtime(entry)
        elif operation == "resume":
            if entry.timed_out:
                self.fail(entry, "PM resume client exceeded deadline")
            elif current != entry.device:
                self.fail(entry, "Device changed during PM resume", "blocked")
            elif rc == 3 and self.clock() < entry.resume_deadline:
                entry.next_check = self.clock() + 0.5
            elif rc:
                self.fail(entry, "PM resume failed or exceeded readiness deadline")
            else:
                entry.phase = "active"
                entry.next_check = self.clock()
        elif operation in ("end", "shutdown-end"):
            entry.end_succeeded = rc == 0 and not entry.timed_out
            if entry.device.port in self.pause_targets and (
                    not entry.end_succeeded or entry.cancel_requested or self.clock() >= entry.deadline
                    or current != entry.device or entry.phase != 'ending'):
                self.pause_targets.pop(entry.device.port)
            if self.direct_stop and (not entry.end_succeeded or self.clock() >= entry.deadline
                                     or entry.phase != 'ending' or current != entry.device):
                self.direct_stop = None
            if operation == "shutdown-end":
                # Both the post-END read and close must have succeeded on the
                # same FD. A receipt is local to this process and this boot.
                tokens = entry.kernel_tokens
                if (entry.end_succeeded and not entry.cancel_requested and
                        self.clock() < entry.deadline and entry.phase == 'ending' and
                        current == entry.device and valid_kernel_tokens(tokens) and
                        output == (f'shutdown-quiesced pid={entry.device.pid} port_token={tokens[0]} '
                                   f'instance_token={tokens[1]}\n')):
                    self.shutdown_proofs[current.port] = (current, tuple(tokens))
                else:
                    entry.end_succeeded = False
                    entry.error = 'Shutdown END unverified; observing stock return only, no repeat'
                    self.notice('shutdown_unverified', entry.device, entry.error)
            elif rc:
                entry.error = "END failed; only observing verified return, no repeat"
            if entry.return_phase:
                self.host.log('return_end', port=entry.device.port, origin_pid=entry.origin_pid,
                              return_phase=entry.return_phase, operation=operation,
                              end_succeeded=entry.end_succeeded,
                              observed_pid=current.pid if current else None,
                              observed_driver=current.driver if current else None)
            entry.phase = "returning"
            entry.deadline = self.clock() + RETURN_SECONDS
            self.remember(entry)

    def retire_returned_timeout(self, entry, current):
        """Retire an attested, ended cold-native timeout, not its replacement.

        A fresh 100a already on xpad proves observed return only. It grants no
        ownership: defer discovery until a new scan and all normal start gates.
        Never migrate historical attempted tokens or retry the old instance.
        """
        diagnostic = entry.bootstrap_diagnostic
        status = diagnostic.get('reported_kernel_status') or {}
        if (self.inhibited or entry.job is not None or
                entry.origin_pid not in RECEIVER_PIDS or entry.device.pid != entry.origin_pid or
                not entry.bootstrap_started or not entry.end_attempted or
                not entry.end_succeeded or not entry.kernel_tokens or
                diagnostic.get('source_instance') != entry.device.token or
                diagnostic.get('timed_out', True) or diagnostic.get('returncode') != 1 or
                status.get('state') != 8 or status.get('error') != -errno.ETIMEDOUT or
                status.get('failed_stage') != 5 or status.get('pad') != 0 or
                status.get('imu') != 0 or status.get('handover') != 0 or
                [status.get('port_token'), status.get('instance_token')] != entry.kernel_tokens or
                current.port != entry.device.port or current.parent != entry.device.parent or
                current.token == entry.device.token or current.token in self.attempted or
                current.pid != '100a' or current.driver != 'xpad'):
            return False
        self.record_failure(entry, 'observed_100a_xpad')
        self.leases.pop(current.port, None)
        self.entries.pop(current.port)
        self.discovery_deferred.add(current.port)
        # Old failed token, history, pause and per-port budget are preserved.
        # Persist retirement before any future acquisition can be considered.
        self.save()
        self.notice('returned_start_candidate', current,
                    'Cold-native timeout ended; new 100a requires fresh budgeted discovery')
        return True

    def detach_receiver(self, entry):
        original = entry.device
        entry.cleanup_attempted = True
        self.remember(entry)  # A failed write or lost result must never be retried.
        self.host.detach_quiesced(original, entry.kernel_tokens)
        fresh = self.host.scan()
        self.merge_scan_errors(fresh)
        free = replace(original, driver=None)
        if original.port in self.port_errors or fresh.get(original.port) != free:
            raise Unsafe('Exact receiver interface not verified free after detach')
        return free

    def release_upgrade_receiver(self, entry, current):
        """One exact END and one kernel-checked detach, only in this daemon."""
        original, tokens = self.upgrade_targets[entry.device.port]
        if entry.phase == 'blocked':
            return
        if (current != original or entry.device != original or entry.kernel_tokens != list(tokens) or
                not valid_kernel_tokens(entry.kernel_tokens) or entry.cleanup_attempted or entry.error):
            raise Unsafe('Upgrade ownership changed or return unresolved')
        if not entry.end_attempted:
            self.start(entry, 'end')
            entry.phase = 'ending'
            self.remember(entry)
            return
        if entry.phase != 'returning' or not entry.end_succeeded:
            raise Unsafe('Upgrade END unverified; no detach or second END')
        free = self.detach_receiver(entry)
        self.attempted.add(original.token)
        lease = self.leases.pop(original.port)
        try:
            self.save()
        except OSError:
            self.leases[original.port] = lease
            raise
        entry.phase = 'upgrade_released'
        entry.device = free

    def pause_receiver(self, entry, current):
        """One kernel-checked handoff. No generic restore and no attach retries."""
        port = entry.device.port
        original, tokens = self.pause_targets[port]
        # A concurrent stop may drain a pause accepted before the signal,
        # just as for 105e/0924. A stop alone can never create a target.
        if (not self.paused or self.tmr.runs or self.port_errors
                or getattr(self.host, 'input_error', '') or self.upgrade_targets is not None
                or self.budget_boot != self.host.boot_id or entry.device != original
                or current != original or entry.kernel_tokens != list(tokens)
                or entry.error or entry.status_conflict or entry.cleanup_attempted
                or entry.phase != 'returning' or entry.return_phase not in ('active', 'receiver_wait')
                or not entry.end_succeeded or entry.cancel_requested or entry.timed_out
                or self.clock() >= entry.deadline):
            raise Unsafe('Unverified pause after END. No xpad handoff.')
        if self.clock() < entry.deadline - RETURN_SECONDS + XPAD_GRACE_SECONDS:
            return
        saved = self.host.load()
        record = self.leases[port]
        if (record.get('device') != asdict(original) or record.get('kernel_tokens') != list(tokens)
                or record.get('phase') != 'returning' or record.get('end_succeeded') is not True
                or record.get('end_attempted') is not True or record.get('cleanup_attempted') is not False
                or record.get('origin_pid') != entry.origin_pid or saved.get('paused') is not True
                or saved.get('boot_id') != self.budget_boot or saved.get('leases', {}).get(port) != record):
            raise Unsafe('Saved ownership changed during pause')
        self.pause_targets.pop(port)
        entry.cleanup_attempted = True
        self.remember(entry)
        self.host.handoff_xpad(original, entry.kernel_tokens)
        fresh = self.host.scan()
        self.merge_scan_errors(fresh)
        restored = replace(original, driver='xpad')
        if self.port_errors or fresh.get(port) != restored or self.host.boot_id != self.budget_boot:
            raise Unsafe('Exact receiver not verified on xpad after pause')
        # A receipt is observation only. Persist it in the same transaction
        # that retires ownership. Never give a saved receipt write authority.
        self.paused_xpad[port] = {'device': asdict(restored), 'origin_pid': entry.origin_pid}
        self.attempted.add(restored.token)
        lease = self.leases.pop(port)
        try:
            self.save()
        except OSError:
            self.leases[port] = lease
            self.paused_xpad.pop(port)
            raise
        entry.phase, entry.device = 'released', restored
        self.normal_since = None
        self.notice('pause_xpad', restored, f'Confirmed {restored.pid}/xpad on the same IF0 after END')

    def return_one(self, entry, current):
        if not current:
            return
        if entry.device.port not in self.leases:
            # A budget-blocked candidate was never acquired. It grants no
            # cleanup authority if somebody else subsequently binds it.
            return
        if self.upgrade_targets is not None and entry.device.port in self.upgrade_targets:
            self.release_upgrade_receiver(entry, current)
            return
        if current.parent != entry.device.parent:
            self.fail(entry, "Hub lifetime changed; return target not trusted", "blocked")
            return
        if (entry.device.driver != "gs_native" and
                current.driver == "gs_native" and not entry.kernel_tokens):
            # Also covers daemon loss between intent and confirmed acquisition.
            # An intent alone cannot prove who attached the native driver.
            self.fail(entry, "Acquisition unconfirmed; native binding needs manual recovery", "blocked")
            return
        if entry.origin_pid in SAME_INSTANCE_PIDS:
            self.return_direct(entry, current)
            return
        if entry.origin_pid != "100a" and entry.origin_pid not in RECEIVER_PIDS:
            self.fail(entry, "Unknown original PID; no return commands", "blocked")
            return
        if current.pid in SAME_INSTANCE_PIDS:
            self.fail(entry, f"Unexpected {current.pid} replacement of standard model; no return commands", "blocked")
            return
        if current.pid == "100a":
            self.pause_targets.pop(current.port, None)
            if current.token != entry.device.token:
                if current.driver == "xpad":
                    if self.retire_returned_timeout(entry, current):
                        return
                    entry.phase = "released"  # Observed only; no write to a replacement.
                    self.record_failure(entry, "observed_100a_xpad")
                    entry.device = current
                    self.attempted.add(current.token)
                    self.leases.pop(current.port, None)
                    self.save()
                else:
                    self.fail(entry, "Unowned new 100a instance; no return binding attempted", "blocked")
                return
            if current.driver in ("gs_native", None):
                if entry.cleanup_attempted:
                    entry.phase = "blocked"
                    entry.error = "100a return attempt unresolved; manual attention required"
                    self.remember(entry)
                    return
                entry.cleanup_attempted = True
                self.remember(entry)
                self.host.restore(current)
            elif current.driver != "xpad":
                self.fail(entry, "Foreign driver prevents xpad return")
                return
            entry.phase = "released"
            self.record_failure(entry, "verified_100a_xpad")
            entry.device = current
            self.attempted.add(current.token)
            self.leases.pop(current.port, None)
            self.save()
        elif current.pid not in RECEIVER_PIDS or current.pid != entry.device.pid:
            self.fail(entry, f"Unowned new {current.pid} instance; no return commands", "blocked")
            return
        elif entry.phase == "blocked":
            return  # Keep observing; no repeated END, log or state-file storm.
        elif not entry.end_attempted:
            if current.token != entry.device.token:
                self.fail(entry, f"Unowned new {current.pid} instance; no END attempted", "blocked")
                return
            if current.driver != "gs_native":
                self.fail(entry, f"Foreign {current.pid} owner; no END or rebind attempted", "blocked")
                return
            shutdown = self.can_shutdown_end(entry, current)
            entry.device = current
            entry.return_phase = entry.phase
            self.start(entry, "shutdown-end" if shutdown else "end")
            entry.phase = "ending"
            self.remember(entry)
        elif current.port in self.pause_targets:
            self.pause_receiver(entry, current)
        elif self.clock() >= entry.deadline:
            # Strict release remains observation only. Never guess a mode packet.
            if (self.paused and not self.stopping and not entry.error and not entry.status_conflict
                    and entry.phase == 'returning' and entry.return_phase in ('active', 'receiver_wait')
                    and entry.end_succeeded and current == entry.device and valid_kernel_tokens(entry.kernel_tokens)):
                entry.paused_timeout = (current, tuple(entry.kernel_tokens), entry.deadline)
                entry.direct_timeout = entry.origin_pid == current.pid and current.pid in RECEIVER_PIDS
            end = 'confirmed' if entry.end_succeeded else 'unconfirmed'
            if current != entry.device:
                advice = 'Receiver instance or owner changed. Verify the device before taking any action.'
            elif entry.paused_timeout:
                advice = (('Already native at claim. ' if entry.direct_timeout else '') +
                          'END stopped the session. Keep management paused for Xbox return. '
                          'For native play only, use gamesir-native recover if status says recoverable.')
            elif self.paused:
                advice = 'Keep management paused. If stuck, unplug only this receiver until absence is confirmed.'
            else:
                advice = 'Management is not paused. Verify the device and service status before taking action.'
            message = (f"Return deadline: still {current.pid}, IF0={current.driver or 'unbound'}, "
                       f"origin={entry.origin_pid}, from={entry.return_phase or 'unknown'}, END={end}. "
                       f"100a/xpad unconfirmed. Check USB ID and interface 0. {advice}")
            self.fail(entry, message, "blocked")
            self.remember(entry)

    def return_direct(self, entry, current):
        """Quiesce only the original same-PID instance, then verify xpad."""
        pid = entry.origin_pid
        if entry.device.pid != pid or current.pid != pid:
            self.fail(entry, "Direct-start PID changed; no speculative return commands", "blocked")
            return
        if current.token != entry.device.token:
            if current.driver == "xpad":
                # Only observe a replacement's existing normal binding.
                entry.phase = "released"
                self.record_failure(entry, f"observed_{pid}_xpad")
                entry.device = current
                self.attempted.add(current.token)
                self.leases.pop(current.port, None)
                self.save()
            else:
                self.fail(entry, f"Unowned new {pid} instance; no END or rebind", "blocked")
            return
        if current.driver == "xpad":
            entry.phase = "released"
            self.record_failure(entry, f"observed_{pid}_xpad")
            entry.device = current
            self.attempted.add(current.token)
            self.leases.pop(current.port, None)
            self.save()
            return
        if entry.phase == "blocked":
            return
        if entry.bootstrap_started:
            if current.driver != "gs_native" or not entry.kernel_tokens:
                self.fail(entry, "Direct startup lacks native ownership proof; manual return required", "blocked")
                return
            if not entry.end_attempted:
                if self.direct_stop and not self.healthy_stop(entry, current):
                    self.direct_stop = None
                self.start(entry, "end")
                entry.phase = "ending"
                self.remember(entry)
                return
            if not entry.end_succeeded:
                self.fail(entry, "Direct END unverified; no unbind or second END", "blocked")
                return
        if current.driver not in (None, "gs_native") or entry.cleanup_attempted:
            self.fail(entry, "Direct xpad return unresolved; manual attention required", "blocked")
            return
        entry.cleanup_attempted = True
        self.remember(entry)
        self.host.restore(current)
        try:
            fresh = self.host.scan()
        except (OSError, Unsafe) as error:
            self.defer_observation(entry, error, global_scan=True)
            return  # The persisted one-shot restore is not repeated.
        self.merge_scan_errors(fresh)
        if current.port in self.port_errors:
            return  # Uncertain metadata cannot verify the persisted restore.
        restored = fresh.get(current.port)
        if (not restored or restored.token != current.token or restored.parent != current.parent or
                restored.pid != pid or restored.driver != "xpad"):
            self.fail(entry, f"{pid} xpad return not verified", "blocked")
            return
        if (self.direct_stop == (current, tuple(entry.kernel_tokens))
                and entry.end_succeeded and not entry.cancel_requested and not entry.timed_out
                and self.clock() < entry.deadline and not self.port_errors
                and fresh == {current.port: replace(current, driver='xpad')}):
            self.direct_stop = (restored, tuple(entry.kernel_tokens))
        entry.phase = "released"
        self.record_failure(entry, f"verified_{pid}_xpad")
        entry.device = restored
        self.attempted.add(restored.token)
        self.leases.pop(restored.port, None)
        self.save()

    def tick(self):
        self._tick()
        if self.recovery is not None:
            self.check_recovery()

    def _tick(self):
        # Consume before any scan or claim. An interrupted or uncertain first
        # observation cannot be retried. Never remove the attempted token.
        restart, self.restart_xpad = self.restart_xpad, None
        if restart is not None:
            self.save()
        self.discovery_deferred.clear()
        try:
            fresh = self.host.scan()
            live_boot = getattr(self.host, "boot_id", None)
            if not live_boot and any(e.phase == 'restart_detached' for e in self.entries.values()):
                raise Unsafe("Cannot verify host boot ID for service restart")
            devices = Scan()
            devices.update(fresh)
            devices.errors.update(getattr(fresh, "errors", {}))
            devices.unmanaged.update(getattr(fresh, "unmanaged", ()))
            self.scan_error = ""
        except (OSError, Unsafe) as error:
            self.scan_error = str(error)
            self.direct_stop = None
            self.pause_targets.clear()
            self.normal_since = None
            self.upgrade_since = None
            for entry in self.entries.values():
                entry.absent_since = None  # Unknown is not continuous physical absence.
                entry.paused_timeout = None
                self.reset_health(entry)
            self.host.log("scan_failed", message=str(error))
            self.tmr.tick()
            return
        self.observed = devices
        reason, self.discovery_reason = self.discovery_reason, 'discovery'
        restarts, self.restart_devices = self.restart_devices, {}
        replacements = set()
        if devices or self.absent_port in devices.unmanaged or self.absent_port in devices.errors:
            self.absent_port = None
        if self.direct_stop:
            expected = self.direct_stop[0]
            if (devices.errors or devices != {expected.port: expected} or live_boot != self.budget_boot
                    or getattr(self.host, 'input_error', '')):
                self.direct_stop = None
        # Compare before processing any free interface. A reboot retires
        # the previous boot's record, it cannot authorize a same-boot claim.
        if self.budget_boot != live_boot:
            restart = None
            self.budgets.clear()
            if self.budget_boot is not None and live_boot is not None:
                reason, restarts = 'new_boot', {}
                self.absent_port = None
                # A proven host reboot destroys old kernel objects. This is
                # different from restarting this daemon within the same boot.
                # Keep explicit pause, discard only obsolete epoch ownership.
                self.entries.clear()
                self.leases.clear()
                self.pause_targets.clear()
                self.paused_xpad.clear()
                self.attempted.clear()
            self.budget_boot = live_boot
            self.save()
        self.port_errors = getattr(devices, "errors", {})
        self.merge_scan_errors(devices)
        if self.recovery is not None:
            self.check_recovery()
        self.tmr.tick()
        now = self.clock()
        if self.upgrade_verified(devices):
            if self.upgrade_since is None:
                self.upgrade_since = now
        else:
            self.upgrade_since = None
        if self.managed_returned(devices):
            if self.normal_since is None:
                self.normal_since = now
        else:
            self.normal_since = None
        for port, entry in list(self.entries.items()):
            try:
                if self.profile_job and self.profile_job.device.port == port:
                    continue  # Let the bounded transfer release its FD before getters or END.
                if self.tmr.busy(port):
                    continue  # This owner pins the existing exclusive FD; no status job/END.
                current = devices.get(port)
                if current != entry.device or port in self.port_errors:
                    entry.paused_timeout = None
                    self.pause_targets.pop(port, None)
                if (current != entry.device or port in self.port_errors or
                        entry.phase != 'active' or entry.error or self.inhibited or
                        getattr(self.host, 'input_error', '')):
                    self.reset_health(entry)
                if entry.job is not None:
                    if self.inhibited and entry.operation in ("bootstrap", "resume", 'publish-input') and not entry.cancel_requested:
                        self.host.cancel(entry.job)
                        # It may have completed before cancellation reached it.
                        # Keep the operation so its handoff proof is not lost.
                        entry.cancel_requested = True
                    self.poll_job(entry, devices)
                    if self.scan_error:
                        return  # The global view became unknown after the initial scan.
                    continue
                if port in self.port_errors:
                    # Keep this instance quarantined; it is not proven absent.
                    # Other owned devices can still END and return normally.
                    # port_errors exposes this temporary observation failure.
                    # It must not replace an earlier protocol/runtime error or
                    # linger in entry.error after a complete scan succeeds.
                    entry.absent_since = None
                    continue
                if entry.phase == 'cooldown':
                    self.expire_cooldown(entry)
                    continue
                if entry.phase == "locating":
                    self.locate_handoff(entry, devices)
                    continue
                if not current:
                    # Presence and protocol state are independent. A short USB
                    # gap must not erase failed/blocked and authorize replacement.
                    if entry.absent_since is None:
                        entry.absent_since = now
                    elif now - entry.absent_since >= 10:
                        if entry.error and not self.inhibited:
                            continue  # Unresolved transition requires explicit release.
                        self.record_failure(entry, "physically_absent")
                        self.paused_xpad.pop(port, None)
                        self.leases.pop(port, None)
                        self.entries.pop(port)
                        self.save()
                        if self.paused and not devices and not self.entries and not self.leases:
                            self.absent_port = port
                    continue
                entry.absent_since = None
                same = current.token == entry.device.token and current.parent == entry.device.parent
                if entry.phase == 'restart_detached':
                    if current.pid == '100a':
                        self.return_one(entry, current)
                    elif current != entry.device:
                        self.fail(entry, "Detached receiver changed before restart", "blocked")
                    elif not self.inhibited:
                        # Retire only this verified free instance. Recheck
                        # observation, owner, claim and rate limit on a fresh tick.
                        self.attempted.discard(current.token)
                        self.restart_devices[port] = current
                        self.leases.pop(port)
                        self.entries.pop(port)
                        self.discovery_deferred.add(port)
                        self.save()
                    continue
                if port in self.paused_xpad:
                    if (current.pid == '100a' and current.driver == 'xpad'
                            and current.parent == entry.device.parent and current.token != entry.device.token):
                        # The radio may return later. Observe only, never attach
                        # the new object with a previous session's authority.
                        self.paused_xpad.pop(port)
                        entry.device = current
                        self.attempted.add(current.token)
                        self.normal_since = None
                        self.save()
                    continue
                if entry.phase == "released" and same and current.driver == "xpad":
                    continue
                if entry.phase == "attesting":
                    if entry.candidate != current:
                        entry.candidate = None
                        self.fail(entry, "Handoff candidate changed before attestation", "blocked")
                        self.remember(entry)
                    elif now >= entry.next_check:
                        self.start(entry, "boot-info", current)
                    continue
                if self.inhibited or entry.phase in ("failed", "returning", "ending", "blocked"):
                    # Inhibited starts do not suppress a verified owner's bounded return.
                    self.return_one(entry, current)
                    if self.scan_error:
                        return
                    continue
                if not same:
                    if entry.status_conflict:
                        if not self.retire_obsolete_status(entry, current):
                            self.fail(entry, "Device changed during deferred status access", "blocked")
                        continue
                    # Re-enumeration after a running session is a fresh device.
                    # No handover follows a port or hub replacement implicitly.
                    replacements.add(port)
                    self.leases.pop(port, None)
                    self.entries.pop(port)
                    self.save()
                    continue
                if current.driver != "gs_native" and entry.phase in ("active", "receiver_wait"):
                    self.fail(entry, "Native binding lost; never steal it back")
                    continue
                if entry.phase == "active" and now >= entry.next_check:
                    self.start(entry, "info")
                elif entry.phase == 'receiver_wait' and now >= entry.next_check:
                    self.start(entry, 'boot-info')
                elif entry.phase == 'input_check':
                    if now >= entry.publication_deadline:
                        self.fail(entry, 'Input readiness status deadline; cleanup only')
                    elif now >= entry.next_check:
                        self.start(entry, 'input-info')
                elif entry.phase == 'awaiting_sensor':
                    if now >= entry.publication_deadline:
                        self.fail(entry, 'Input readiness deadline; cleanup only')
                        continue
                    self.host.observe_guard(current)
                    binding = self.host.input_binding(current, entry.publication_meta)
                    sensor = self.host.input_sensor(binding, entry.publication_meta)
                    decision = entry.publication_gate.observe(binding, sensor, self.clock())
                    entry.publication_reason = decision.reason
                    if decision.action == Action.ABORT:
                        self.fail(entry, 'Input readiness: ' + decision.reason)
                    elif decision.action == Action.PUBLISH:
                        entry.phase = 'publishing_input'
                        self.remember(entry)
                        self.start(entry, 'publish-input')
                elif entry.phase in ("checking_start", "waiting_input") and now >= entry.next_check:
                    self.start(entry, "info")
                elif entry.phase == "resuming" and now >= entry.next_check:
                    if now >= entry.resume_deadline:
                        self.fail(entry, "PM resume exceeded readiness deadline")
                    else:
                        self.start(entry, "resume")
            except StatusBusy:
                self.defer_status(entry, "Native control FD busy; status deferred")
            except StatusUnavailable as error:
                self.defer_observation(entry, error, global_scan=error.global_scan)
                if error.global_scan:
                    return
            except StatusChanged as error:
                try:
                    fresh = self.host.scan()
                except (OSError, Unsafe) as observation_error:
                    self.defer_observation(entry, observation_error, global_scan=True)
                    return
                self.merge_scan_errors(fresh)
                if port in self.port_errors:
                    self.defer_observation(entry, self.port_errors[port])
                elif not self.retire_obsolete_status(entry, fresh.get(port)):
                    self.fail(entry, str(error), "blocked")
            except (ReadinessError, subprocess.SubprocessError) as error:
                self.fail(entry, 'Input readiness: ' + str(error))
            except (OSError, Unsafe) as error:
                self.fail(entry, str(error), "blocked")

        for port, device in devices.items():
            if port in self.entries or port in self.discovery_deferred or port in self.port_errors:
                continue
            if self.inhibited or self.recovery is not None or device.pid not in START_PIDS:
                continue
            if device.token in self.attempted and not (
                    isinstance(restart, dict) and live_boot and self.budget_boot == live_boot
                    and device.pid in SAME_INSTANCE_PIDS and device.driver == 'xpad'
                    and not self.port_errors and len(devices) == 1 and not self.leases
                    and not self.entries and not self.tmr.runs and not self.start_retry_in(port)
                    and restart.get('device') == asdict(device)
                    and type(restart.get('at')) in (int, float)
                    and 0 <= now - restart['at'] <= RETURN_SECONDS):
                continue
            if getattr(self.host, 'input_error', ''):
                continue  # Failed monitor must not authorize another takeover.
            if device.driver not in START_OWNERS:
                continue  # No adoption of foreign or unexplained native bindings.
            if not self.budget_available(port):
                self.entries[port] = Entry(device, "cooldown", origin_pid=device.pid)
                continue  # Budget checked before acquisition, including free IF0.
            # Only the checked one-shot xpad restart above can get this far
            # with a previously attempted same-instance token.
            why = ('service_restart' if device.token in self.attempted or restarts.get(port) == device else
                   'replacement' if port in replacements else reason)
            entry = self.entries[port] = Entry(device, "checking_start", origin_pid=device.pid,
                                               claim_reason=why, claim_driver=device.driver or 'free')
            try:
                self.remember(entry)  # Claim intent survives a partial bind/crash.
                self.host.log('claim_start', port=port, origin_pid=device.pid,
                              claim_reason=why, claim_driver=entry.claim_driver)
                self.host.claim(device)
                try:
                    fresh = self.host.scan()
                except (OSError, Unsafe) as error:
                    self.defer_observation(entry, error, global_scan=True)
                    raise
                self.merge_scan_errors(fresh)
                current = fresh.get(port)
                if not current or current.token != device.token or current.driver != "gs_native":
                    raise Unsafe("Instance changed while acquiring native driver")
                entry.device = current
                self.remember(entry)
                self.host.log('claim_verified', port=port, origin_pid=device.pid,
                              claim_reason=why, claim_driver=entry.claim_driver)
                if device.pid in NATIVE_PIDS:
                    self.begin_bootstrap(entry)
                else:
                    self.start(entry, "info")
            except StatusBusy:
                self.defer_status(entry, "Native control FD busy; status deferred")
            except AcquisitionUnchanged as error:
                # The host refused BEFORE any write; an intent is not ownership.
                entry.acquisition_failure = str(error).encode('utf-8', 'replace')[:1024].decode('utf-8', 'ignore')
                self.leases.pop(port, None)
                self.attempted.add(device.token)
                self.fail(entry, str(error), "blocked")
                self.save()
            except StatusUnavailable as error:
                if entry.device.driver != "gs_native":
                    entry.acquisition_failure = str(error).encode('utf-8', 'replace')[:1024].decode('utf-8', 'ignore')
                    self.fail(entry, str(error))  # Partial claim has no fresh native proof.
                else:
                    self.defer_observation(entry, error, global_scan=error.global_scan)
                if error.global_scan:
                    return
            except (OSError, Unsafe) as error:
                if not entry.bootstrap_started and not entry.acquisition_failure:
                    entry.acquisition_failure = str(error).encode('utf-8', 'replace')[:1024].decode('utf-8', 'ignore')
                self.fail(entry, str(error))
                if self.scan_error:
                    return


@dataclass
class Job:
    process: object
    output: bytearray = field(default_factory=bytearray)
    cancelled: bool = False
    output_limited: bool = False


class Host:
    def __init__(self, client, state, sysfs=Path("/sys"), proc=Path("/proc")):
        self.client, self.state, self.sysfs, self.proc = str(client), Path(state), Path(sysfs), Path(proc)
        self.boot_id = None
        self.readiness_enabled = False
        self.readiness_105e_enabled = False
        self.inputs = None
        self.input_error = ''

    def open_tmr(self, device):
        from tmr_native import NativeTmr
        # Explicit root command only; do not probe an older module's unknown
        # ioctl and risk its legacy close semantics. No automatic enablement.
        path = self.sysfs / 'module/gs_native/parameters/experimental_tmr'
        if not path.is_file() or path.read_text().strip() != 'Y':
            raise Unsafe('Experimental TMR interface is disabled')
        self.guard(device)
        backend = NativeTmr(device.node)
        try:
            self.guard(device)
        except Exception:
            backend.close()
            raise
        return backend

    def configure_inputs(self):
        parameters = self.sysfs / 'module/gs_native/parameters'
        if not (parameters / 'defer_input').is_file():
            return  # Legacy, nondeferred kernel; no new operation required.
        self.readiness_enabled = all((parameters / name).read_text().strip() == 'Y'
                                    for name in ('defer_input', 'experimental_gyro', 'experimental_accel'))
        # Optional in older modules. Never infer ZZZ sensor support from PID
        # or the standard controller's opt-in; use the loaded module's flag.
        zzz = parameters / 'experimental_gyro_105e'
        self.readiness_105e_enabled = (self.readiness_enabled and zzz.is_file()
                                      and zzz.read_text().strip() == 'Y')
        if self.readiness_enabled:
            self.inputs = ProcessedInputs()  # Before any claim or bootstrap.

    def input_binding(self, device, meta):
        if meta['uniq'] != f"gsn-{device.interface}-{meta['instance']}":
            raise ReadinessError('Kernel motion identity differs from exact binding tokens')
        return Binding(device.parent, device.token + ':' + str(meta['instance']),
                       str((self.sysfs / 'bus/usb/devices' / device.interface).resolve(strict=True)), meta['uniq'])

    def input_sensor(self, binding, meta):
        if self.input_error:
            raise ReadinessError(self.input_error)
        self.inputs.drain()
        return self.inputs.sensor(binding, meta['sensor'], meta['gyro'], meta['accel'])

    def drain_inputs(self):
        if self.inputs and not self.input_error:
            try:
                self.inputs.drain()
            except (OSError, ReadinessError, UnicodeError) as error:
                self.input_error = str(error)
                self.log('input_monitor_failed', message=self.input_error)

    def log(self, event, **values):
        print(json.dumps({"event": event, **values}), flush=True)

    def load(self):
        path = self.state / "state.json"
        if not path.exists():
            return {}
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_uid or st.st_mode & 0o077:
            raise Unsafe("Unsafe persistent state permissions")
        data = json.loads(path.read_text())
        if not isinstance(data, dict) or not isinstance(data.get("leases", {}), dict):
            raise Unsafe("Invalid persistent state")
        # A corrupt saved ID must not be mistaken for a proven host reboot.
        saved_boot = data.get("boot_id")
        if saved_boot is None and any(isinstance(v, dict) and v.get('phase') == 'restart_detached'
                                      for v in data.get('leases', {}).values()):
            raise Unsafe("Missing saved boot ID for service restart")
        if saved_boot is not None and (not isinstance(saved_boot, str) or not BOOT_ID.fullmatch(saved_boot)):
            raise Unsafe("Invalid saved boot ID")
        return data

    def save(self, value):
        temporary = self.state / "state.new"
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w") as out:
            json.dump(value, out)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temporary, self.state / "state.json")
        fd = os.open(self.state, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    @staticmethod
    def value(path, base=16):
        raw = path.read_text().strip()
        if not raw:
            raise Unsafe(f"Empty USB metadata: {path} (base {base})")
        try:
            return int(raw, base)
        except ValueError as error:
            # Keep the exact field for the quarantined port's diagnostics;
            # invalid/incomplete metadata must never become a device identity.
            raise Unsafe(f"Invalid USB metadata: {path} (base {base})") from error

    def scan(self):
        if self.boot_id is None:
            value = (self.proc / "sys/kernel/random/boot_id").read_text().strip()
            if not BOOT_ID.fullmatch(value):
                raise Unsafe("Missing or invalid host boot ID")
            self.boot_id = value
        result = Scan()
        for path in sorted((self.sysfs / "bus/usb/devices").iterdir()):
            if not PORT.fullmatch(path.name):
                continue
            try:
                if self.value(path / "idVendor") != 0x3537:
                    result.unmanaged.add(path.name)
                    continue
                pid = self.value(path / "idProduct")
                if f"{pid:04x}" not in START_PIDS:
                    result.unmanaged.add(path.name)
                    continue
                device = self.describe(path, pid)
                if device is None:
                    # An unrelated T4 Kaleid on 1004 is not an acquisition error.
                    # Still mark the port occupied to protect any previous lease.
                    result.unmanaged.add(path.name)
                    continue
                result[device.port] = device
            except FileNotFoundError:
                # Incomplete enumeration is unknown, not proof of absence.
                # A following complete scan will observe the true disconnect.
                result.errors[path.name] = "USB metadata changed during enumeration"
            except (OSError, ValueError, Unsafe) as error:
                result.errors[path.name] = str(error)
        return result

    def hid_replacement(self, old):
        """Fingerprint the observed single-interface HID without creating a Device."""
        if not PORT.fullmatch(old.port) or old.pid != '109c' or not old.sysfs_inode:
            return None
        path = self.sysfs / 'bus/usb/devices' / old.port
        parent = path.resolve(strict=True).parent
        hub = parent.stat()
        before = path.stat()
        bus, address = self.value(path / 'busnum', 10), self.value(path / 'devnum', 10)
        if (old.parent != f'{self.boot_id}:{parent}:{hub.st_dev}:{hub.st_ino}'
                or old.parent_inode != hub.st_ino or old.sysfs_inode == before.st_ino
                or bus != old.bus or address == old.address or not 1 <= address <= 127
                or self.value(path / 'idVendor') != 0x3537 or self.value(path / 'idProduct') != 0x0575
                or self.value(path / 'bConfigurationValue', 10) != 1
                or self.value(path / 'bNumInterfaces', 10) != 1):
            return None
        interface = path / old.interface
        owner = interface / 'driver'
        if list(path.glob(old.port + ':*')) != [interface]:
            return None
        first = interface.stat()
        fields = ('bInterfaceNumber', 'bAlternateSetting', 'bInterfaceClass',
                  'bInterfaceSubClass', 'bInterfaceProtocol')
        if (tuple(self.value(interface / name) for name in fields) != (0, 0, 3, 0, 0)
                or not owner.is_symlink() or not owner.samefile(self.sysfs / 'bus/usb/drivers/usbhid')
                or 'gsnative-' + old.interface in os.listdir(self.sysfs / 'class/misc')
                or not os.path.samestat(first, interface.stat())
                or not os.path.samestat(before, path.stat())
                or not os.path.samestat(hub, path.resolve(strict=True).parent.stat())):
            return None
        return before.st_dev, before.st_ino, address, first.st_ino

    def describe(self, path, pid):
        before = path.stat()
        key = f"{pid:04x}"
        if key in EXPERIMENTAL_PIDS and not matches_experimental_receiver(path, key):
            return None
        parent_path = path.resolve().parent
        parent = parent_path.stat()
        if self.value(path / "bConfigurationValue", 10) != 1:
            raise Unsafe("Unexpected USB configuration at " + path.name)
        interfaces = sorted(path.glob(path.name + ":*"))
        if [p.name for p in interfaces] != [path.name + ":1.0", path.name + ":1.1"]:
            raise Unsafe("Unexpected interface set at " + path.name)
        drivers = []
        for index, interface in enumerate(interfaces):
            expected_class = (0xff, 0x5d, 1) if pid == 0x100a and index == 0 else (
                (3, 0, 0) if pid == 0x100a else (0xff, 0x47, 0xd0))
            actual = tuple(self.value(interface / field) for field in
                           ("bInterfaceClass", "bInterfaceSubClass", "bInterfaceProtocol"))
            if (actual != expected_class or self.value(interface / "bInterfaceNumber") != index or
                    self.value(interface / "bAlternateSetting", 10) != 0):
                raise Unsafe("Unexpected interface descriptor at " + interface.name)
            expected = ({2: (3, 32), 0x82: (3, 32)} if pid == 0x100a else
                        {2: (3, 64), 0x82: (3, 64)}) if index == 0 else (
                            {4: (3, 64), 0x84: (3, 64)} if pid == 0x100a else {})
            endpoints = {self.value(ep / "bEndpointAddress"):
                         (self.value(ep / "bmAttributes"), self.value(ep / "wMaxPacketSize"))
                         for ep in interface.glob("ep_*")}
            if endpoints != expected:
                raise Unsafe("Unexpected endpoints at " + interface.name)
            if any(not 1 <= self.value(ep / "bInterval") <= 255 for ep in interface.glob("ep_*")):
                raise Unsafe("Invalid interrupt interval at " + interface.name)
            driver = interface / "driver"
            drivers.append(driver.resolve().name if driver.is_symlink() else None)
        if drivers[1] != ("usbhid" if pid == 0x100a else None):
            raise Unsafe("Unexpected interface-1 owner at " + path.name)
        bus, address = self.value(path / "busnum", 10), self.value(path / "devnum", 10)
        after = path.stat()
        if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
            raise Unsafe("Device changed while reading descriptors")
        token = f"{self.boot_id}:{path.resolve()}:{before.st_dev}:{before.st_ino}:{bus}:{address}:{pid:04x}"
        parent_token = f"{self.boot_id}:{parent_path}:{parent.st_dev}:{parent.st_ino}"
        return Device(path.name, token, parent_token, f"{pid:04x}", bus, address, drivers[0],
                      before.st_ino, parent.st_ino)

    def guard(self, expected):
        self.check_access(expected, observation=False)

    def profile_guard(self, expected, cancelled):
        self.check_access(expected, observation=False, cancelled=cancelled)

    def observe_guard(self, expected):
        self.check_access(expected, observation=True)

    def tmr_guard(self, expected):
        """Continuity check for an already pinned TMR FD, never USB authority.

        The exclusive FD plus kernel tokens/epoch are checked by Maintenance.
        Acquiring a lease and sending Start/Finish/Exit still use guard().
        No cached process audit or receiver-presence shortcut is used here.
        """
        observed = self.scan()
        if (expected.driver != 'gs_native' or expected.port in observed.errors
                or observed.get(expected.port) != expected):
            raise Unsafe('Native TMR device identity/binding changed')

    def acquisition_guard(self, expected):
        try:
            self.check_access(expected, observation=False, acquisition=True)
        except AcquisitionAutoprobe as change:
            # One complete read-only recheck, not a retry of an acquisition or
            # bootstrap. The strict second pass must see a stable exact owner.
            self.guard(change.current)
            return change.current
        return expected

    def check_access(self, expected, *, observation, acquisition=False, cancelled=None):
        def observe():
            try:
                result = self.scan()
            except (OSError, Unsafe) as error:
                if observation:
                    raise StatusUnavailable(str(error), global_scan=True) from error
                raise
            if expected.port in getattr(result, "errors", {}):
                raise (StatusUnavailable if observation else PortUnavailable)(result.errors[expected.port])
            return result.get(expected.port)

        def verify(actual, message):
            if actual == expected:
                return
            if (acquisition and expected.driver is None and
                    actual == replace(expected, driver="xpad")):
                raise AcquisitionAutoprobe(actual)
            # Name differing fields without exposing tokens/paths in diagnostics.
            changed = (','.join(key for key in asdict(expected)
                               if getattr(actual, key) != getattr(expected, key))
                       if isinstance(actual, Device) else 'missing or incomplete device metadata')
            raise (StatusChanged if observation else PortUnavailable)(message + ': ' + changed)

        verify(observe(), "Device identity/binding changed before operation")
        if observation and expected.driver != "gs_native":
            raise Unsafe("Native status requires the exact native binding")
        target = f"/dev/bus/usb/{expected.bus:03d}/{expected.address:03d}"
        control_busy = False
        for process in self.proc.iterdir():
            if cancelled and cancelled():
                raise Unsafe("Profile operation interrupted during ownership check")
            if not process.name.isdigit() or int(process.name) == os.getpid():
                continue
            try:
                for index, fd in enumerate((process / "fd").iterdir()):
                    if cancelled and index % 64 == 0 and cancelled():
                        raise Unsafe("Profile operation interrupted during ownership check")
                    try:
                        name = os.readlink(fd).removesuffix(" (deleted)")
                    except FileNotFoundError:
                        continue
                    if observation and name == expected.node:
                        control_busy = True
                    elif not observation and name in (target, expected.node):
                        raise PortUnavailable("Foreign device handle held by PID " + process.name)
            except FileNotFoundError:
                continue
            except PermissionError as error:
                raise Unsafe("Cannot exclude foreign device ownership") from error
        # Check again after a potentially long process scan.
        verify(observe(), "Device changed during ownership check")
        if control_busy:
            raise StatusBusy("Native control FD busy; status deferred")

    def check_return_support(self):
        directory = self.sysfs / 'bus/usb/drivers/gs_native'
        if any(not (directory / ('return_xpad_' + pid)).is_file() for pid in FALLBACK_PIDS):
            raise Unsafe('Loaded gs_native lacks instance-bound xpad return. '
                         'Release existing devices with the matching manager before upgrading.')

    def check_upgrade_support(self, device, kernel_tokens):
        if (device.pid not in RECEIVER_PIDS or device.driver != 'gs_native' or
                not valid_kernel_tokens(kernel_tokens)):
            raise Unsafe('Invalid upgrade release owner or tokens')
        self.claim_request(device)
        path = self.sysfs / f'bus/usb/drivers/gs_native/release_upgrade_{device.pid}'
        if not path.is_file() or path.is_symlink():
            raise Unsafe(f'Loaded gs_native lacks exact {device.pid} upgrade release')
        return path

    def check_recovery_support(self, device, kernel_tokens):
        self.check_upgrade_support(device, kernel_tokens)
        path = self.sysfs / f'bus/usb/drivers/gs_native/acquire_{device.pid}'
        if not path.is_file() or path.is_symlink():
            raise Unsafe('Loaded gs_native lacks scoped receiver acquisition')

    def check_xpad_support(self, device, kernel_tokens):
        if (device.pid not in RECEIVER_PIDS or device.driver != 'gs_native'
                or not valid_kernel_tokens(kernel_tokens)):
            raise Unsafe('Invalid xpad handoff owner or tokens')
        self.claim_request(device)
        drivers = self.sysfs / 'bus/usb/drivers'
        attribute = drivers / 'gs_native' / ('return_xpad_' + device.pid)
        if (not attribute.is_file() or attribute.is_symlink() or not (drivers / 'xpad/bind').is_file()):
            raise Unsafe('Exact xpad handoff unavailable. Keep native binding.')
        return attribute

    def handoff_xpad(self, device, kernel_tokens):
        attribute = self.check_xpad_support(device, kernel_tokens)
        self._release_quiesced(device, kernel_tokens, attribute, 'xpad')

    def detach_quiesced(self, device, kernel_tokens):
        attribute = self.check_upgrade_support(device, kernel_tokens)
        self._release_quiesced(device, kernel_tokens, attribute, None)

    def _release_quiesced(self, device, kernel_tokens, attribute, owner):
        action = 'xpad handoff' if owner else 'upgrade release'
        interface = self.sysfs / 'bus/usb/devices' / device.port / device.interface
        fd = os.open(interface, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            self.guard(device)
            identity = os.fstat(fd)
            request = (f'{self.claim_request(device).rstrip()} {identity.st_ino} '
                       f'{kernel_tokens[0]} {kernel_tokens[1]}\n').encode('ascii')
            if not 0 < identity.st_ino < 2**64 or len(request) >= 192:
                raise Unsafe(f'Invalid exact {device.pid} {action} request')
            out = os.open(attribute, os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
            try:
                if os.write(out, request) != len(request):
                    raise Unsafe(f'Incomplete {device.pid} {action}')
            finally:
                os.close(out)
            self.guard(replace(device, driver=owner))
            if not os.path.samestat(identity, interface.lstat()):
                raise Unsafe(f'{device.pid} interface changed during {action}')
        finally:
            os.close(fd)

    def write_xpad_return(self, device):
        owner = {None: 1, 'gs_native': 2}[device.driver]
        interface = self.sysfs / 'bus/usb/devices' / device.port / device.interface
        fd = os.open(interface, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            self.guard(device)
            inode = os.fstat(fd).st_ino
            request = f'{self.claim_request(device).rstrip()} {inode} {owner}\n'.encode('ascii')
            attribute = self.sysfs / 'bus/usb/drivers/gs_native' / ('return_xpad_' + device.pid)
            out = os.open(attribute, os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
            try:
                if os.write(out, request) != len(request):
                    raise Unsafe('Incomplete instance-bound xpad return')
            finally:
                os.close(out)
        finally:
            os.close(fd)

    def claim(self, device):
        try:
            if device.pid not in START_PIDS or device.driver not in START_OWNERS:
                raise Unsafe("Only a validated free or xpad-owned start interface can be acquired")
            self.claim_request(device)
            attribute = "acquire_" + device.pid
            if not (self.sysfs / "bus/usb/drivers/gs_native" / attribute).is_file():
                raise Unsafe("Kernel lacks scoped " + attribute + "; no binding changed")
        except (OSError, Unsafe) as error:
            raise AcquisitionUnchanged(str(error)) from error
        self.write_acquire(device)

    def write_acquire(self, device):
        try:
            device = self.acquisition_guard(device)
            if device.driver not in START_OWNERS:
                raise Unsafe("Scoped acquisition refuses a foreign or native owner")
            request = self.claim_request(device)
        except (OSError, Unsafe) as error:
            raise AcquisitionUnchanged(str(error)) from error
        # Pin and validate the exact USB object in the kernel before releasing
        # optional xpad. No userspace name-based unbind and no xpad dependency.
        path = self.sysfs / "bus/usb/drivers/gs_native" / ("acquire_" + device.pid)
        with path.open("w") as out:
            out.write(request)

    @staticmethod
    def claim_request(device):
        if (not PORT.fullmatch(device.port) or len(device.interface) >= 64 or device.pid not in START_PIDS or
                type(device.bus) is not int or not 0 < device.bus <= 65535 or
                type(device.address) is not int or not 0 < device.address <= 127 or
                any(type(value) is not int or not 0 < value < 2**64
                    for value in (device.sysfs_inode, device.parent_inode))):
            raise Unsafe("Invalid exact-instance kernel claim metadata")
        request = (f"1 {device.interface} {device.bus} {device.address} "
                   f"{device.sysfs_inode} {device.parent_inode}\n")
        if len(request.encode("ascii")) >= 192:
            raise Unsafe("Scoped kernel claim exceeds ABI limit")
        return request

    def write_claim(self, device):
        self.guard(device)
        if device.driver is not None:
            raise Unsafe("Scoped claim requires an unbound interface")
        request = self.claim_request(device)
        # Unlike generic driver/bind, the kernel atomically checks both kernfs
        # inode identities under the USB locks and grants only this synchronous
        # caller a one-shot probe. Autoprobe cannot consume or retain the grant.
        path = self.sysfs / "bus/usb/drivers/gs_native" / ("claim_" + device.pid)
        with path.open("w") as out:
            out.write(request)

    def restore(self, device):
        self.guard(device)
        if device.pid not in FALLBACK_PIDS or device.driver not in (None, "gs_native", "xpad"):
            raise Unsafe("Only known fallback products can be returned to xpad")
        if device.driver == "xpad":
            return
        if not (self.sysfs / "bus/usb/drivers/xpad/bind").is_file():
            raise Unsafe("xpad fallback unavailable; no native unbind, manual recovery required")
        self.write_xpad_return(device)
        current = self.scan().get(device.port)
        if not current or current.token != device.token or current.driver != "xpad":
            raise Unsafe("xpad return not verified")

    def start(self, operation, device, kernel_tokens=None):
        guard = self.observe_guard if operation in READ_ONLY else self.guard
        guard(device)
        argv = [self.client, operation, device.node]
        if operation == "bootstrap" and device.pid == "100a":
            argv.append("--handoff-xpad")
        elif requires_tokens(operation, device.pid):
            if (not isinstance(kernel_tokens, list) or len(kernel_tokens) != 2 or
                    any(type(value) is not int or not 0 < value < 2**64 for value in kernel_tokens)):
                raise Unsafe("Native operation requires exact positive kernel ownership tokens")
            argv.extend(["--expect-port", str(kernel_tokens[0]),
                         "--expect-instance", str(kernel_tokens[1])])
            if operation == 'shutdown-end' and device.pid == '106b':
                argv.extend(['--expect-pid', device.pid])
        child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, close_fds=True, start_new_session=True)
        os.set_blocking(child.stdout.fileno(), False)
        return Job(child)

    def haptics(self, device, commands):
        """Only the bounded private ABI, on the manager's validated instance."""
        if getattr(device, 'pid', None) not in NATIVE_PIDS:
            raise Unsafe("Motor output requires a native G7 Pro")
        if not 1 <= len(commands) <= 4:
            raise Unsafe("Expected one to four bounded motor commands")
        payloads = []
        seen = set()
        for motor, amplitude, duration, cancel in commands:
            if (type(motor) is not int or not 0 <= motor <= 3 or motor in seen or
                    type(amplitude) is not int or type(duration) is not int or type(cancel) is not bool or
                    (cancel and (amplitude or duration)) or
                    (not cancel and not (1 <= amplitude <= 100 and 1 <= duration <= 1000))):
                raise Unsafe("Invalid bounded haptic command")
            seen.add(motor)
            payloads.append(struct.pack("=8I", 1, motor, amplitude, duration, int(cancel), 0, 0, 0))
        self.guard(device)
        fd = os.open(device.node, os.O_RDWR | os.O_CLOEXEC | os.O_NOFOLLOW)
        try:
            if not stat.S_ISCHR(os.fstat(fd).st_mode):
                raise Unsafe("Native haptic control is not a character device")
            # A same-port node can be replaced between guard and open. Recheck
            # after acquiring the FD; it now pins the exact kernel instance.
            self.guard(device)
            for payload in payloads:
                # struct gsn_pulse ABI 1, GSN_PULSE_CANCEL=1. No arbitrary ioctl.
                fcntl.ioctl(fd, 0x40204773, payload)
        finally:
            os.close(fd)

    def poll(self, job):
        def drain():
            # Bound work as well as retained bytes, even for a noisy writer.
            for _ in range(32):
                try:
                    data = os.read(job.process.stdout.fileno(), 4096)
                except BlockingIOError:
                    return "again"
                if not data:
                    return "eof"
                remaining = 65536 - len(job.output)
                job.output.extend(data[:remaining])
                if len(data) > remaining:
                    job.output_limited = True
                    self.cancel(job)
            return "budget"

        first = drain()
        rc = job.process.poll()
        if rc is None:
            return None
        # Exit can follow the last EAGAIN with the success record still unread.
        # Keep nonblocking mode: inherited pipes must not hang the supervisor.
        final = first if first == "eof" else drain()
        if final == "budget":
            return None
        job.process.stdout.close()
        if final != "eof":
            return 1, job.output.decode("utf-8", "replace") + "\nERROR: stdout remained open after client exit"
        if job.output_limited:
            return 1, job.output.decode("utf-8", "replace") + "\nERROR: native client output exceeded limit"
        return rc, job.output.decode("utf-8", "replace")

    @staticmethod
    def cancel(job):
        if not job.cancelled and job.process.poll() is None:
            job.process.send_signal(signal.SIGTERM)
            job.cancelled = True


@dataclass
class ControlClient:
    deadline: float
    incoming: bytearray = field(default_factory=bytearray)
    command: object = None
    outgoing: memoryview | None = None


class ControlServer:
    """One bounded administrative request per connection in the main selector."""
    MAX_CLIENTS = 4
    REQUEST_LIMIT = 2048
    IO_SECONDS = 1

    def __init__(self, manager, selector, listener, clock=time.monotonic):
        self.manager, self.selector, self.listener = manager, selector, listener
        self.clock = clock
        self.clients = {}
        selector.register(listener, selectors.EVENT_READ, self)

    def drop(self, conn):
        del self.clients[conn]
        self.selector.unregister(conn)
        conn.close()

    def reply(self, conn, result):
        client = self.clients[conn]
        client.command = None
        encoded = json.dumps(result).encode() + b'\n'
        if len(encoded) > 1024 * 1024:
            encoded = b'{"ok":false,"error":"Control response exceeds limit"}\n'
        client.outgoing = memoryview(encoded)
        client.deadline = self.clock() + self.IO_SECONDS
        self.selector.modify(conn, selectors.EVENT_WRITE, self)

    def attach(self, conn):
        if len(self.clients) >= self.MAX_CLIENTS:
            conn.close()
            return
        try:
            conn.setblocking(False)
            _, uid, _ = struct.unpack('3i', conn.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            self.selector.register(conn, selectors.EVENT_READ, self)
        except OSError:
            conn.close()
            return
        self.clients[conn] = ControlClient(self.clock() + self.IO_SECONDS)
        if uid:
            self.reply(conn, {'ok': False, 'error': 'Root control only'})

    def read(self, conn, client):
        part = conn.recv(self.REQUEST_LIMIT + 1 - len(client.incoming))
        data = client.incoming
        data.extend(part)
        if data.startswith(b'{'):
            if len(data) > self.REQUEST_LIMIT or (b'\n' in data and
                    (not data.endswith(b'\n') or data.count(b'\n') != 1)):
                raise Unsafe('One bounded newline-terminated TMR request required')
            if not data.endswith(b'\n'):
                if not part:
                    raise Unsafe('Incomplete TMR request')
                return
            client.command = json.loads(data)
        else:
            if len(data) > 32:
                raise Unsafe('Oversized control command')
            word = data.decode('ascii').strip()
            # Legacy callers may send one full management verb without newline.
            # A distinct prefix is required: old peers also send "release"
            # without a newline. A fragmented upgrade must never invoke it.
            verbs = ('status', 'pause', 'release', 'resume', 'upgrade-release', 'recover')
            if part and b'\n' not in data and word not in verbs and any(v.startswith(word) for v in verbs):
                return
            if word not in verbs:
                raise Unsafe('Invalid control command')
            if word in ('pause', 'recover') and data != word.encode() + b'\n':
                if part and data == word.encode():
                    return
                raise Unsafe('Expected one complete pause or recovery request')
            client.command = 'release-upgrade' if word == 'upgrade-release' else word
        # Mark a complete request. tick() serializes state changes with device work.
        self.selector.modify(conn, selectors.EVENT_WRITE, self)

    def handle(self, key, mask):
        conn = key.fileobj
        if conn is self.listener:
            try:
                peer, _ = self.listener.accept()
            except BlockingIOError:
                return
            except OSError as error:
                self.manager.host.log('control_accept_failed', message=str(error))
                return
            self.attach(peer)
            return
        client = self.clients.get(conn)
        if client is None:
            return
        try:
            if client.outgoing and mask & selectors.EVENT_WRITE:
                sent = conn.send(client.outgoing[:65536])
                if not sent:
                    raise BrokenPipeError('Control client disconnected')
                client.outgoing = client.outgoing[sent:]
                if not client.outgoing:
                    self.drop(conn)
            elif client.command is None and not client.outgoing and mask & selectors.EVENT_READ:
                self.read(conn, client)
        except BlockingIOError:
            pass
        except (OSError, ValueError, RecursionError, Unsafe) as error:
            if client.outgoing:
                self.manager.host.log('control_disconnected', message=str(error))
                self.drop(conn)
            else:
                self.reply(conn, {'ok': False, 'error': str(error)})

    def tick(self):
        # Limit synchronous command/ownership work across all ready control peers.
        dispatched = False
        for conn, client in list(self.clients.items()):
            if self.clock() >= client.deadline:
                if client.outgoing:
                    self.drop(conn)
                else:
                    self.reply(conn, {'ok': False, 'error': 'Control request deadline exceeded'})
            elif client.command is not None and not dispatched:
                dispatched = True
                try:
                    result = {'ok': True, **self.manager.command(client.command)}
                except UpgradeObserving as error:
                    result = {'ok': False, 'error': str(error), 'observing': True}
                except (OSError, ValueError, RecursionError, Unsafe) as error:
                    result = {'ok': False, 'error': str(error)}
                self.reply(conn, result)

    def close(self):
        for conn in list(self.clients):
            self.drop(conn)
        self.selector.unregister(self.listener)


def private_directory(path):
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = path.lstat()
    if not stat.S_ISDIR(st.st_mode) or st.st_uid or st.st_mode & 0o077:
        raise Unsafe("Directory must be root-owned and mode 0700: " + str(path))


class HapticBackend:
    def __init__(self, manager):
        self.manager = manager

    def selections(self):
        if self.manager.inhibited or self.manager.scan_error:
            return {}
        return {hashlib.sha256(entry.device.token.encode()).hexdigest(): entry
                for port, entry in self.manager.entries.items()
                if entry.phase == "active" and entry.device.pid in NATIVE_PIDS and
                entry.device.driver == "gs_native" and port not in self.manager.port_errors and
                self.manager.observed.get(port) == entry.device}

    def busy(self, entry):
        active = getattr(self.manager, 'profile_job', None)
        return bool(active and active.device.port == entry.device.port or
                    entry.job is not None or self.manager.tmr.busy(entry.device.port))

    def devices(self):
        return {identity: {"name": "GameSir G7 Pro", "port": entry.device.port,
                           "busy": self.busy(entry)}
                for identity, entry in self.selections().items()}

    def apply(self, identity, commands):
        from haptics_broker import Busy
        entry = self.selections().get(identity)
        if entry is None:
            raise Unsafe("Haptic instance is no longer owned and active")
        if self.busy(entry):
            raise Busy("Native control FD is in use by manager operation")
        self.manager.host.haptics(entry.device, commands)


def system_shutdown_target(*, service_only=False):
    """Distinguish kernel shutdown from an explicit service stop/restart.

    Default service dependencies keep shutdown.target waiting for our stop.
    SIGTERM, logind announcements and a userspace-only reboot are insufficient.
    Query PID 1 from the main loop, not from a signal handler.
    """
    targets = ('poweroff.target', 'reboot.target')
    service = 'gamesir-native.service'
    units = (*targets, 'shutdown.target', 'soft-reboot.target', service)

    def query(*args):
        return subprocess.run(
            ['/usr/bin/systemctl', '--system', '--no-pager', *args],
            env={'LC_ALL': 'C', 'SYSTEMD_COLORS': '0'}, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
            timeout=1).stdout.decode('ascii')

    try:
        states = ('running\n', 'degraded\n') if service_only else ('stopping\n',)
        if query('show', '--property=SystemState', '--value') not in states:
            return None
        listing = query('--plain', '--full', '--no-legend', 'list-jobs', *units)
        jobs = {}
        for line in listing.splitlines():
            number, unit, action, state = line.split()
            if not number.isdecimal() or unit in jobs or unit not in units:
                return None
            jobs[unit] = (action, state)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    if service_only:
        for action in ('stop', 'restart'):
            if jobs == {service: (action, 'running')}:
                return action
        return None
    for target in targets:
        if jobs == {service: ('stop', 'running'), 'shutdown.target': ('start', 'waiting'),
                    target: ('start', 'waiting')}:
            return target
    return None


def desktop_status(manager):
    """Advisory, redacted view. Never publish paths, tokens, errors or commands."""
    def view(phase, device=None, remaining=0, *, result=''):
        driver = device.driver if device else ''
        if device and driver not in ('gs_native', 'xpad'):
            driver = 'free' if driver is None else 'other'
        row = dict(phase=phase, paused=manager.paused, pid=device.pid if device else '',
                   driver=driver, remaining=math.ceil(max(0, min(600, remaining))))
        if result:
            row['return_state'] = result
        return row

    observed, entries = manager.observed, manager.entries
    if (manager.stopping or manager.scan_error or manager.port_errors or manager.tmr.runs
            or manager.upgrade_targets is not None or not manager.budget_boot
            or manager.budget_boot != getattr(manager.host, 'boot_id', None)):
        return view('unknown')
    # A previous failure in recent_failures is history, not a current block.
    for port, entry in entries.items():
        if entry.phase == 'blocked':
            if not entry.end_attempted or port not in manager.leases:
                return view('unknown')
            current = observed.get(port)
            if current and (current.parent != entry.device.parent or current.pid != entry.device.pid
                            or len(observed) != 1 or len(entries) != 1
                            or current.driver == 'gs_native' and current.token != entry.device.token):
                return view('unknown')
            if (manager.paused and current and current.pid in NATIVE_PIDS
                    and current.driver in ('gs_native', 'xpad')):
                if manager.recovery_candidate() == current:
                    return view('blocked', current, result='recoverable')
                # This display hint survives a daemon restart, unlike the
                # live stop proof. Both outcomes keep the lease and block resume.
                direct = (entry.direct_timeout and entry.origin_pid == current.pid
                          and current.pid in RECEIVER_PIDS and current == entry.device
                          and current.driver == 'gs_native' and entry.end_succeeded is True
                          and entry.end_attempted is True and valid_kernel_tokens(entry.kernel_tokens))
                return view('blocked', current, result='native' if direct else 'failed')
            return view('blocked', current)
    if manager.paused:
        if manager.returned():
            if any(d.driver not in START_OWNERS for d in observed.values()):
                return view('unknown')
            # The privileged resume check also requires every retained
            # released entry to be present. Wait out transient USB gaps.
            for port, entry in entries.items():
                current = observed.get(port)
                if (entry.phase != 'released' or entry.status_conflict
                        or entry.device.pid not in FALLBACK_PIDS and not manager.confirmed_xpad(port)):
                    return view('unknown')
                if current is None:
                    return view('returning')
                if (current.pid != entry.device.pid or current.token != entry.device.token
                        or current.parent != entry.device.parent or current.driver != 'xpad'):
                    return view('unknown')
            # Describe the *current* binding even after a replug. This
            # does not change any previous failure record or resume policy.
            if len(observed) == 1:
                current = next(iter(observed.values()))
                if current.pid == '100a' and current.driver == 'xpad':
                    return view('paused', current, result='stock')
                if manager.confirmed_xpad(current.port):
                    return view('paused', current, result='xpad')
                if current.pid in RECEIVER_PIDS:
                    return view('paused', current, result='native')
            if not observed and manager.absent_port:
                return view('paused', result='absent')
            return view('paused')
        for port, entry in entries.items():
            if entry.phase in ('ending', 'returning'):
                remaining = entry.deadline - manager.clock() if entry.phase == 'returning' else 0
                return view('returning', observed.get(port), remaining)
        if not manager.leases and (manager.absent_port or entries and manager.normal_since is not None):
            return view('returning')
        return view('unknown')
    if not entries and not observed and not manager.leases:
        return view('idle')
    if len(entries) == 1:
        port, entry = next(iter(entries.items()))
        if entry.phase == 'cooldown' and not manager.leases and observed.get(port) == entry.device:
            return view('cooldown', entry.device, manager.start_retry_in(port))
    if (not entries or entries.keys() != observed.keys() or entries.keys() != manager.leases.keys()
            or getattr(manager.host, 'input_error', '')):
        return view('unknown')
    for port, entry in entries.items():
        if (entry.phase not in ('active', 'receiver_wait') or entry.error or entry.status_conflict
                or entry.end_attempted or entry.device != observed[port]
                or entry.device.driver != 'gs_native' or not valid_kernel_tokens(entry.kernel_tokens)):
            return view('unknown')
    phase = 'active' if any(e.phase == 'active' for e in entries.values()) else 'receiver_wait'
    return view(phase, next(iter(observed.values())) if len(observed) == 1 else None)


class DesktopStatus:
    """Atomic, read-only snapshot in the root-owned /run directory.

    Only the main daemon writes this small tmpfs file. It accepts no requests
    and cannot be used to authorize an action. A failed write must never stop
    the service. Readers reject stale data even after an unclean exit.
    """
    def __init__(self, path=Path('/run/gamesir-native-status.json')):
        self.path = path
        self.last = None
        self.next_refresh = 0
        self.failed = False

    def publish(self, manager):
        now = time.clock_gettime_ns(time.CLOCK_BOOTTIME)
        data = desktop_status(manager)
        if now < self.next_refresh and (self.failed or data == self.last):
            return
        self.next_refresh = now + 1_000_000_000
        try:
            # Create an unpredictable sibling with mode 0600. Set read bits
            # only after the entire sanitized payload has been written.
            fd, temporary = tempfile.mkstemp(dir=self.path.parent, prefix='.gamesir-status-')
            try:
                with os.fdopen(fd, 'wb') as stream:
                    schema = 2 if 'return_state' in data else 1
                    stream.write(json.dumps(dict(schema=schema, daemon=os.getpid(), stamp=now, **data)).encode())
                    stream.flush()
                    os.fchmod(stream.fileno(), 0o644)
                os.replace(temporary, self.path)
            finally:
                Path(temporary).unlink(missing_ok=True)
            self.last, self.failed = data, False
        except OSError:
            if not self.failed:
                manager.host.log('desktop_status_unavailable', message='Read-only service status unavailable')
            self.failed = True

    def close(self):
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass  # The timestamp and the system service PID expire independently.


def daemon(args):
    from haptics_broker import Broker, SocketServer
    private_directory(args.runtime)
    private_directory(args.state)
    lock = (args.runtime / "daemon.lock").open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    host = Host(args.client, args.state)
    # Check before reading or advancing persistent leases on a mixed upgrade.
    host.check_return_support()
    host.configure_inputs()
    manager = Manager(host)
    # The service unit loads only this explicit opt-in configuration.
    for name in ("bootstrap_mode", "enable_output", "persistent_mode"):
        if (Path("/sys/module/gs_native/parameters") / name).read_text().strip() != "Y":
            raise Unsafe("Required gs_native parameter is not enabled: " + name)
    sockpath = args.runtime / "control.sock"
    sockpath.unlink(missing_ok=True)
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(sockpath))
    os.chmod(sockpath, 0o600)
    server.listen(4)
    server.setblocking(False)
    selector = selectors.DefaultSelector()
    control_server = ControlServer(manager, selector, server)
    haptic_server = None
    haptics = Broker(HapticBackend(manager))
    try:
        haptic_server = SocketServer(haptics, selector)
    except (OSError, KeyError) as error:
        manager.host.log("haptics_unavailable", message=str(error))
    profile_server = None
    try:
        from profile_service import ProfileServer
        profile_server = ProfileServer(manager, selector, haptics)
    except (OSError, ImportError) as error:
        manager.host.log("profiles_unavailable", message=str(error))
    stop = []

    def on_signal(_sig, _frame):
        if not stop:
            stop.append(_sig)

    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)
    stop_deadline = None
    desktop = DesktopStatus()
    try:
        while True:
            host.drain_inputs()
            if stop and stop_deadline is None:
                # A system shutdown is not the user's persistent Deadband pause.
                stop_deadline = time.monotonic() + RETURN_SECONDS + JOB_SECONDS["bootstrap"] + 5
                manager.begin_stop(stop[0])
            manager.tick()
            if profile_server:
                profile_server.tick()
            if haptic_server:
                haptic_server.tick()
            if stop_deadline is not None:
                result = manager.stop_result(stop_deadline)
                if result is not None:
                    return result
            desktop.publish(manager)
            control_server.tick()
            for key, mask in selector.select(0.1):
                key.data.handle(key, mask)
    finally:
        desktop.close()
        control_server.close()
        if profile_server:
            profile_server.close()
        manager.tmr.close()
        if host.inputs:
            host.inputs.close()
        if haptic_server:
            haptic_server.close()
        server.close()
        selector.close()
        sockpath.unlink(missing_ok=True)
        lock.close()


def control(args):
    def request(command):
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(3)
            connection.connect(str(args.runtime / "control.sock"))
            connection.sendall(command.encode() + b"\n")
            answer = bytearray()
            while not answer.endswith(b"\n"):
                chunk = connection.recv(65536)
                if not chunk or len(answer) > 1024 * 1024:
                    raise Unsafe("Incomplete/oversized service response")
                answer.extend(chunk)
            result = json.loads(answer)
            if result.get("ok") is not True:
                if command == 'upgrade-release' and result.get('observing') is True:
                    raise UpgradeObserving(result.get('error', 'Manager is busy'))
                raise Unsafe(result.get("error", "Control failed"))
            return result

    upgrade = args.command == 'release-upgrade'
    if upgrade:
        # A periodic read-only getter must not randomly block a package update.
        # Never retry accepted commands or interrupt jobs or calibration.
        deadline = time.monotonic() + JOB_SECONDS['info']
        while True:
            try:
                result = request('upgrade-release')
                break
            except UpgradeObserving:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.25)
    else:
        result = request(args.command)
    success = True
    if args.command == 'recover':
        deadline = time.monotonic() + 65
        while True:
            devices = result.get('devices', {})
            row = next(iter(devices.values())) if len(devices) == 1 else {}
            success = False
            if (result.get('paused') is not False or result.get('returned') is not False
                    or result.get('scan_error') or result.get('port_errors')
                    or row.get('claim_reason') != 'recover' or row.get('present') is not True
                    or row.get('observed_driver') != 'gs_native' or row.get('pid') not in RECEIVER_PIDS
                    or row.get('observed_pid') != row.get('pid') or row.get('error')
                    or row.get('status_conflict') or time.monotonic() >= deadline):
                break
            if row.get('phase') in ('active', 'receiver_wait'):
                success = True
                break
            time.sleep(0.25)
            result = request("status")
    elif args.command in ("release", "pause") or upgrade:
        deadline = time.monotonic() + RETURN_SECONDS + 15
        while True:
            success = ((result.get('upgrade_ready') is True and result.get('paused') is True)
                       if upgrade else result.get('returned') is True)
            if success or time.monotonic() >= deadline:
                break
            if (upgrade or args.command == 'pause') and any(
                    e['phase'] == 'blocked' for e in result.get('devices', {}).values()):
                break
            time.sleep(0.25)
            result = request("status")
    print(json.dumps(result, indent=2))
    return 0 if success else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("daemon", "status", "pause", "release", "release-upgrade", "resume", "recover"))
    parser.add_argument("--runtime", type=Path, default=Path("/run/gamesir-native"))
    parser.add_argument("--state", type=Path, default=Path("/var/lib/gamesir-native"))
    parser.add_argument("--client", type=Path, default=Path("/usr/lib/gamesir-native/gsnative-ctl"))
    args = parser.parse_args(argv)
    if os.geteuid():
        parser.error("Root authorization is required for service control")
    try:
        return daemon(args) if args.command == "daemon" else control(args)
    except (OSError, ValueError, Unsafe) as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
