#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Run installed kernel checkpatch and Clang analyzer, without loading code."""
import json
from pathlib import Path
import platform
import plistlib
import shlex
import subprocess
import sys
from build_kernel import run_local
from kernel_toolchain import kernel_family
from package_alpha import DKMS_SOURCE_FILES

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build/kernel"
REPORT = ROOT / "build/results"


def compiler_args(saved, source):
    """Keep only the compile step, never replay Kbuild's linker or objtool."""
    tokens = shlex.split(saved)
    if ";" in tokens:
        # A single-object module may combine Clang, LTO and objtool in
        # one savedcmd. Only analyze a complete, matching translation unit.
        tokens = tokens[:tokens.index(";")]
    if (len(tokens) < 5 or Path(tokens[0]).name != "clang" or
            tokens[-4:] != ["-c", "-o", source.stem + ".o", str(source)] or
            any(t in ("-c", "-o", "&&", "||", "|") for t in tokens[:-4])):
        raise ValueError(f"Unexpected Clang compilation for {source}")
    return [t for t in tokens[:-4] if not t.startswith("-Wp,-MMD")] + [str(source)]


def analyze(source_root, build):
    headers = Path("/lib/modules") / platform.release() / "build"
    if kernel_family(headers) != 'clang':
        raise SystemExit('Clang analyzer requires a Clang kernel build; '
                         'GCC kernel flags are not translated or discarded')
    REPORT.mkdir(parents=True, exist_ok=True)
    args = [str(headers / "scripts/checkpatch.pl"), "--no-tree", "--strict",
            "--ignore", "CAMELCASE", "--file", *DKMS_SOURCE_FILES]
    checked = subprocess.run(args, cwd=source_root, capture_output=True, text=True, timeout=60)
    (REPORT / "kernel-checkpatch.log").write_text(checked.stdout + checked.stderr)
    results = []
    for source in DKMS_SOURCE_FILES:
        path = Path(source)
        if path.parent != Path("kernel") or path.suffix != ".c":
            continue
        name = path.stem
        cmdfile = build / f".{name}.o.cmd"
        line = next(line for line in cmdfile.read_text().splitlines() if line.startswith("savedcmd_"))
        command = compiler_args(line.split(" := ", 1)[1], source_root / path)
        output = BUILD / f"{name}-analysis.plist"
        output.unlink(missing_ok=True)
        command += ["--analyze", "-Xanalyzer", "-analyzer-output=plist",
                    "-Wno-unused-command-line-argument", "-o", str(output)]
        result = subprocess.run(command, cwd=build, capture_output=True, text=True, timeout=60)
        (REPORT / f"{name}-analyzer.log").write_text(result.stdout + result.stderr)
        diagnostics = plistlib.loads(output.read_bytes()).get("diagnostics", []) if output.is_file() else None
        results.append({"translation_unit": name, "returncode": result.returncode,
                        "diagnostics": None if diagnostics is None else len(diagnostics),
                        "stderr_warning": "warning:" in result.stderr.lower(),
                        "passed": result.returncode == 0 and diagnostics == [] and "warning:" not in result.stderr.lower()})
    report = {"passed": checked.returncode == 0 and all(r["passed"] for r in results),
              "checkpatch_files": DKMS_SOURCE_FILES,
              "checkpatch_returncode": checked.returncode, "checkpatch_ignored": ["CAMELCASE: kernel USB descriptor members"],
              "clang_static_analyzer": results, "sparse": "not executed",
              "hardware_access": False, "loaded_module": False,
              "limits": "Static analysis does not model all kernel allocation/refcount/URB/workqueue concurrency semantics"}
    (REPORT / "kernel-static-analysis.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(run_local(analyze))
