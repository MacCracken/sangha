#!/usr/bin/env bash
# sangha — the full gate run (port plan §6): the reference side, the build, the parity corpus on three targets,
# benchmarks, fuzzing, hygiene, the lock, the audit and the probes. Adapted from rasayan 2.0.1's scripts/gates.sh
# (ushma's, kimiya's handoff/gates/gates.sh originally). A step whose tooling doesn't exist yet is reported as SKIP
# with the milestone that brings it, never silently passed.
#
#   bash scripts/gates.sh                                   # logs in build/gates/ (gitignored)
#   bash scripts/gates.sh > build/gates/gates.log 2>&1      # the whole run in one file
#
# Rules (CLAUDE.md, port plan §4 step 8):
# - everything is written under the repo (build/ is gitignored), never /tmp;
# - steps run one at a time: never two wine or qemu processes at once;
# - a wine run can be truncated under load and still exit 0, so every test log must carry its summary lines, and the
#   parity summary must be the same line on every target;
# - no Rust is compiled or run anywhere (ADR-004);
# - nothing is staged: the maintainer does all git.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${OUT:-$ROOT/build/gates}"
case "$OUT" in
    /*) ;;
    *) OUT="$ROOT/$OUT" ;;
esac
case "$OUT" in
    "$ROOT"/*) ;;
    *) echo "gates.sh: OUT must be under the repo ($ROOT), not $OUT"; exit 2 ;;
esac
mkdir -p "$OUT"
cd "$ROOT" || exit 2

# Diagnostics that come from vendored lib/ (none at the pin so far). Anything else is sangha's and fails the count.
KNOWN='^warning:lib/'

# Every step that exits nonzero is named at the end, and the run then exits 1. Each step prints its wall time.
FAILED=()
TIMES=()
T0=$(date +%s)
now() { date +%s.%N; }
elapsed() { awk -v a="$1" -v b="$2" 'BEGIN { printf "%.1f", b - a }'; }
run() { # PAT=<grep -E> [TAILN=n] run <cmd...>
    echo "=== $*"
    local s e rc
    s=$(now)
    "$@" > "$OUT/step.out" 2>&1
    rc=$?
    e=$(now)
    grep -v '^note:' "$OUT/step.out" | grep -iE "${PAT:-.}" | tail -"${TAILN:-4}"
    echo "--- exit $rc ($(elapsed "$s" "$e") s)"
    TIMES+=("$(elapsed "$s" "$e") s  $*")
    [ "$rc" -eq 0 ] || FAILED+=("$* (exit $rc)")
}
skip() { echo "=== SKIP: $*"; }

# ── 1. The reference: the golden corpus against its accurate models (Python + MPFR; ADR-004; no Rust is run) ─────
PAT='self-checks|Error|assert' run python3 -I -B scripts/oracle/mpfr.py
PAT='current|STALE|not what|Error|Traceback' run python3 -I -B scripts/oracle/gen.py --check .
PAT='modules|disagree|FAILED|no model|correction|Error|Traceback|collective_data' run python3 -I -B scripts/oracle/validate.py .
# src/fmtf.cyr is impetus's printer at its pinned hash, renamed (and, with ../rasayan, rasayan's copy renamed).
if [ -f ../rasayan/src/fmtf.cyr ]; then
    PAT='current|stale|DIFFERS|identical|SKIP|pinned' run python3 -I -B scripts/vendor_fmtf.py --check-rasayan
else
    PAT='current|stale|SKIP|pinned' run python3 -I -B scripts/vendor_fmtf.py --check
fi
# src/crmath*.cyr are pramana 2.0.2's correctly rounded primitives at its tag, renamed (SKIP without ../pramana); every
# vendored table recomputed from MPFR; every primitive against MPFR on ~690,000 arguments, on three targets (ADR-006).
PAT='current|stale|SKIP|refus|no ' run python3 -I -B scripts/vendor_crmath.py --check
PAT='DIFFERS|crmath_tables|Error|Traceback' run python3 -I -B scripts/oracle/crmath_tables.py
PAT='MISMATCH|DIFFER|cr_verify:|special values|args:' TAILN=8 \
    run python3 -I -B scripts/oracle/cr_verify.py --quick --targets elf,aarch64,pe
# The accuracy report: every float row's distance from its function's exact answer (port plan §5.1). The distances
# are not gated; a stale report, or a float function with no exact model, is.
PAT='exact:|NO MODEL|STALE|Error|Traceback' run python3 -I -B scripts/oracle/exact.py . --check

# ── 2. Build ─────────────────────────────────────────────────────────────────────────────────────────────────────
PAT='OK|error|warn|FAIL' run cyrius build src/main.cyr build/sangha
bw=$(grep -i warning "$OUT/step.out" | grep -viE "$KNOWN" | wc -l)
echo "sangha warning lines (build): $bw"
[ "$bw" -eq 0 ] || FAILED+=("cyrius build ($bw warning lines)")
if grep -q '^\[lib\]' cyrius.cyml; then
    PAT='current|stale|differ|error|checked' TAILN=6 run cyrius distlib --check
else
    skip "cyrius distlib --check (M1, with [lib])"
fi
if [ -f docs/examples/basic.cyr ]; then
    mkdir -p build/examples
    example() {
        cyrius build docs/examples/basic.cyr build/examples/basic || return 1
        ./build/examples/basic > build/examples/basic.out || return 1
        cmp build/examples/basic.out docs/examples/basic.expected && echo "basic.expected: identical"
    }
    PAT='OK|warn|error|identical|differ' run example
else
    skip "docs/examples/basic.cyr (M7)"
fi
# The documentation's code: every ```cyrius block in README.md and docs/guides/ builds warning-free and runs (M7).
PAT='doc snippets|FAIL' run python3 -I -B scripts/doc_snippets.py .

# ── 3. The parity corpus on every target, one at a time: ELF, ELF --bounds, PE (wine), aarch64 (qemu) ─────────────
for t in '' --bounds --win --aarch64; do
    log="$OUT/test${t:-_elf}.log"
    echo "=== cyrius test $t"
    s=$(now)
    # WINEDEBUG=-all: wine's own diagnostics (an `err:virtual` line when a test asks the allocator for 2^40 bytes, which
    # it must refuse) are the emulator's, not the tests'; cr_verify.py runs wine the same way.
    WINEDEBUG=-all cyrius test $t > "$log" 2>&1
    rc=$?
    e=$(now)
    echo "--- exit $rc ($(elapsed "$s" "$e") s)"
    TIMES+=("$(elapsed "$s" "$e") s  cyrius test $t")
    grep -E 'parity summary' "$log" | tr -d '\r'
    grep -E '^[0-9]+ passed, [0-9]+ failed' "$log" | tail -1 | tr -d '\r'
    warns=$(grep -i warning "$log" | grep -viE "$KNOWN" | wc -l)
    echo "sangha warning lines: $warns"
    [ "$rc" -eq 0 ] || FAILED+=("cyrius test $t (exit $rc)")
    grep -qE 'parity summary: .* 0 failing' "$log" || FAILED+=("cyrius test $t (no clean parity summary)")
    tr -d '\r' < "$log" | grep -qE '^[1-9][0-9]* passed, 0 failed$' \
        || FAILED+=("cyrius test $t (no clean file summary)")
    [ "$warns" -eq 0 ] || FAILED+=("cyrius test $t ($warns sangha warning lines)")
done
echo "=== three targets: parity summaries and per-function lines"
sums=$(for t in _elf --bounds --win --aarch64; do grep -E 'parity summary' "$OUT/test$t.log" | tr -d '\r'; done \
    | sort -u | wc -l)
echo "distinct parity summary lines across ELF, --bounds, PE, aarch64: $sums"
[ "$sums" -eq 1 ] || FAILED+=("parity summaries differ across targets ($sums distinct)")
gated() { tr -d '\r' < "$1" | grep -vE '^note:|^ +note: CYRIUS_TARGET_WIN|^warning:lib/'; }
for t in --bounds --win --aarch64; do
    if ! diff <(gated "$OUT/test_elf.log") <(gated "$OUT/test$t.log") > "$OUT/diff$t.out"; then
        echo "test $t differs from ELF:"
        head -10 "$OUT/diff$t.out"
        FAILED+=("cyrius test $t output differs from ELF")
    fi
done

# ── 4. Benchmarks, fuzzing, coverage, hygiene, lock, audit ───────────────────────────────────────────────────────
PAT='passed|failed|ns avg|ns \(' TAILN=8 run cyrius bench
grep -qE '^=== [1-9][0-9]* passed, 0 failed ===$' "$OUT/step.out" || FAILED+=("cyrius bench (no clean summary)")
PAT='passed|failed|FAIL|fuzz' run cyrius fuzz --poison --bounds
if grep -qE '^fn sng_' src/*.cyr 2>/dev/null; then
    PAT='Functions executed|failed|below' run cyrius coverage --exec --min 80
else
    skip "cyrius coverage --exec --min 80 (no public sng_ fn in src/ until M1: nothing to measure)"
fi
echo "=== fmt/lint/doc per file"
s=$(now)
fails=0
for f in src/*.cyr tests/*.tcyr tests/*.bcyr tests/*.fcyr tests/*.cyr scripts/probes/*.cyr docs/examples/*.cyr; do
    [ -f "$f" ] || continue
    cyrius fmt --check "$f" > /dev/null 2>&1 || { echo "fmt FAIL $f"; fails=$((fails + 1)); }
    # p10 holds the f64 traps on purpose: its diagnostics are what it measures.
    case "$f" in scripts/probes/p10_*) continue ;; esac
    cyrius lint "$f" 2>&1 | grep -E '^[1-9][0-9]* warnings?$|: warning' && { echo "  ^ lint $f"; fails=$((fails + 1)); }
done
for f in src/*.cyr docs/examples/*.cyr; do
    [ -f "$f" ] || continue
    cyrius doc --check "$f" 2>&1 | grep -E '[1-9][0-9]* undocumented' && { echo "  ^ doc $f"; fails=$((fails + 1)); }
done
e=$(now)
echo "--- fmt/lint/doc failures $fails ($(elapsed "$s" "$e") s)"
TIMES+=("$(elapsed "$s" "$e") s  fmt/lint/doc per file")
[ "$fails" -eq 0 ] || FAILED+=("fmt/lint/doc ($fails)")
PAT='.' run cyrius vet src/main.cyr
PAT='.' TAILN=2 run cyrius deps --locked
# Read by its own exit status: never piped (a pipe would report the last command's status).
PAT='ok:|FAIL|error|passed|failed' TAILN=8 run cyrius audit

# ── 5. The probes (M0 steps 4 and 9): every one builds warning-free on three targets and passes ──────────────────
PAT='probe|differ|own checks|FAIL|retrying' TAILN=30 run bash scripts/probes/run.sh

# ── 6. Parity and upstream bookkeeping (from M1: every Rust public item has its Cyrius name; every Rust test is
# carried; every stand-in is marked and its request drafted) ───
if [ -f scripts/surface_parity.py ]; then
    PAT='MISSING|STALE|UNKNOWN|surface parity' run python3 -I -B scripts/surface_parity.py .
else
    skip "scripts/surface_parity.py (M1, with the first public fn)"
fi
if [ -f scripts/rust_test_ledger.py ]; then
    PAT='LEDGER|STALE|rust-test ledger' run python3 -I -B scripts/rust_test_ledger.py . --check
else
    skip "scripts/rust_test_ledger.py (M1)"
fi
# The upstream ledger (port plan §8), from the first UPSTREAM(Ln) note in src/ (M1 part 2a).
PAT='LEDGER|UNVERIFIED|upstream ledger' run python3 -I -B scripts/upstream_ledger.py --check

echo "=== staged (must be empty: the maintainer does all git)"
git diff --cached --name-only
[ -z "$(git diff --cached --name-only)" ] || FAILED+=("staged files (the maintainer does all git)")

echo "=== step times"
printf '  %s\n' "${TIMES[@]}"
echo "=== total $(( $(date +%s) - T0 )) s"
if [ "${#FAILED[@]}" -gt 0 ]; then
    echo "=== FAILED: ${#FAILED[@]} step(s)"
    printf '  %s\n' "${FAILED[@]}"
    exit 1
fi
echo "=== all steps exited 0"
