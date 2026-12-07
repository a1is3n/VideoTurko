#!/usr/bin/env python3
"""Cheap local gate before a cloud run: applies the ggml part of patches/SERIES.txt to a temporary copy tree
and checks that patch 0026 (set64) landed in ggml_set_impl and NOT in ggml_acc_impl.

Usage: python -I scripts/yama_set64_kapisi.py [--ggml DIR]   (DIR = a clean checkout of the pinned ggml commit;
without it the pinned commit is fetched shallow into a new temp directory; needs git and network).
Exit 0 = PASS, 1 = FAIL. Writes only inside the temp directory; deletes nothing."""
import re, subprocess, sys, tempfile, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
GGML_HASH = "d803c238f67915fb825a9aa4df27b99356d51597"


def run(*a, cwd=None):
    r = subprocess.run(a, cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("FAIL: %s -> %s" % (" ".join(a), r.stderr.strip()[:300]))
    return r.stdout


def body(text, head):
    k = text.index(head)
    m = text.index("\n}\n", k)
    return text[k:m]


def main():
    args = sys.argv[1:]
    src = pathlib.Path(args[args.index("--ggml") + 1]) if "--ggml" in args else None
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="vt_set64_"))
    work = tmp / "ggml"
    if src:
        run("git", "clone", "-q", "--no-hardlinks", str(src), str(work))
    else:
        work.mkdir()
        run("git", "init", "-q", cwd=work)
        run("git", "config", "core.autocrlf", "false", cwd=work)
        run("git", "remote", "add", "o", "https://github.com/ggml-org/ggml.git", cwd=work)
        run("git", "fetch", "-q", "--depth", "1", "o", GGML_HASH, cwd=work)
        run("git", "checkout", "-q", "FETCH_HEAD", cwd=work)
    run("git", "config", "core.autocrlf", "false", cwd=work)
    series = [l.strip() for l in (ROOT / "patches/SERIES.txt").read_text(encoding="utf-8").splitlines()
              if l.strip().startswith("ggml/")]
    for p in series:
        run("git", "apply", "--whitespace=nowarn", str(ROOT / "patches" / p), cwd=work)
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("PASS  " if cond else "FAIL  ") + msg)
        ok = ok and cond

    g = (work / "src/ggml.c").read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    s = body(g, "static struct ggml_tensor * ggml_set_impl(")
    a = body(g, "static struct ggml_tensor * ggml_acc_impl(")
    check("wide[4]" in s and "0x36345453" in s, "ggml_set_impl writes the 64-bit values (wide[4], marker)")
    check("GGML_ASSERT(offset < (size_t)(1 << 30))" not in s, "ggml_set_impl has no 1 GiB assert")
    check("GGML_ASSERT(offset < (size_t)(1 << 30))" in a and "wide" not in a and "int32_t params[] = { nb1, nb2, nb3, offset, inplace ? 1 : 0 };" in a,
          "ggml_acc_impl unchanged (assert and int32 params present, no wide)")
    check(g.count("wide[4]") == 1, "exactly one place writes wide[4] in ggml.c")
    ops = (work / "src/ggml-cpu/ops.cpp").read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    for fn in ("ggml_compute_forward_set_f32", "ggml_compute_forward_set_i32"):
        b = body(ops, "static void %s(" % fn)
        check("set_wide" in b and "0x36345453" in b, "ops.cpp %s reads the marker and the wide values" % fn)
    check(ops.count("set_wide[4]") == 2, "ops.cpp: only the two set readers changed (acc/others untouched)")
    cu = (work / "src/ggml-cuda/set.cu").read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    check("set_wide" in cu and "0x36345453" in cu, "set.cu reads the marker and the wide values")
    print("temp tree: %s (left in place; safe to delete with the safe-delete script)" % tmp)
    print("SONUC: " + ("GECTI" if ok else "KIRMIZI"))
    return 0 if ok else 1


sys.exit(main())
