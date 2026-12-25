#!/usr/bin/env bash
# sangha — the M0 probes (port plan §4 steps 4 and 9; write-ups in docs/development/port-parity.md).
#
#   bash scripts/probes/run.sh            # build every probe, run each on x86_64 ELF, aarch64 (qemu) and PE (wine)
#
# A probe must build with no warning line on every target, exit 0 and print its "<probe>: done" line (a wine run can
# truncate its output under load and still exit 0; such a run is retried once, and the retry is printed). A probe with a Python reference (scripts/probes/<probe>.py:
# Rust's semantics read from source text, nothing run in Rust) must also agree with it on every "= " line
# (scripts/probes/compare.py: class A, a NaN matching any NaN); one without checks its own claims and exits 1 when
# one fails. Targets run one at a time.
#   p1_math       the math check (step 4)                        reference
#   p2_adjacency  the adjacency representation (ADR-008)          self-checking; its timings mean something on ELF
#   p3_alloc      fallible allocation, checked sizes, injection   self-checking
#   p4_sort       f64 total-order sort and select, integer sort   reference
#   p5_u128       u128 sums and their conversion to f64           reference
#   p6_strategies the IPD with strategies as fn pointer + context  reference
#   p7_json       serde_json's bytes for every serde type; reads    reference (it writes build/probes/p7_*.tsv too)
#   p8_messages   the error record, 1.1.0's messages, Display      reference (the probe reads the reference's inputs)
#   p9_results    Result payloads, multi-value returns, structs    self-checking
#   p11_bundle    the library files with the manifest's stdlib     self-checking
# Then, once each:
#   p10_f64_hygiene  holds the f64 traps on purpose: it must give exactly 9 diagnostics, and its exponent-literal
#                    trap (-D P10_EXPONENT) must be a compile error (ELF build only; nothing to run)
#   p11_names.py     every sangha name prefixed, none defined in the stdlib or any sibling bundle (Python)
# Everything is written under build/probes/ (gitignored), never /tmp.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 2
OUT=build/probes
mkdir -p "$OUT"
FAILED=()

for p in p1_math p2_adjacency p3_alloc p4_sort p5_u128 p6_strategies p7_json p8_messages p9_results p11_bundle; do
    ref=0
    if [ -f "scripts/probes/$p.py" ]; then
        ref=1
        if ! python3 -I -B "scripts/probes/$p.py" > "$OUT/$p.ref" 2> "$OUT/$p.ref.err"; then
            cat "$OUT/$p.ref.err"
            FAILED+=("reference $p")
            continue
        fi
    fi
    for t in elf aarch64 pe; do
        case $t in
            elf) flag=""; bin="$OUT/$p"; run="./$bin" ;;
            aarch64) flag="--aarch64"; bin="$OUT/$p-aarch64"; run="qemu-aarch64 ./$bin" ;;
            pe) flag="--win"; bin="$OUT/$p.exe"; run="wine ./$bin" ;;
        esac
        if ! cyrius build $flag "scripts/probes/$p.cyr" "$bin" > "$OUT/$p-$t.build" 2>&1; then
            FAILED+=("build $p ($t)")
            grep -vE '^note' "$OUT/$p-$t.build" | head -5
            continue
        fi
        if grep -q 'warning' "$OUT/$p-$t.build"; then
            FAILED+=("warnings $p ($t)")
        fi
        $run > "$OUT/$p-$t.out" 2> "$OUT/$p-$t.err"
        rc=$?
        # An emulator under load can exit 0 without the probe's output: one retry, reported (cr_verify.py's rule).
        if [ "$rc" -eq 0 ] && ! grep -q "^$p: done" "$OUT/$p-$t.out"; then
            echo "  (retrying $p on $t: exit 0 with $(wc -l < "$OUT/$p-$t.out") lines)"
            $run > "$OUT/$p-$t.out" 2> "$OUT/$p-$t.err"
            rc=$?
        fi
        if [ "$rc" -ne 0 ] || ! grep -q "^$p: done" "$OUT/$p-$t.out"; then
            FAILED+=("run $p ($t): exit $rc, $(wc -l < "$OUT/$p-$t.out") lines")
            continue
        fi
        if [ "$ref" -eq 0 ]; then
            echo "$p ($t): its own checks pass"
        elif python3 -I -B scripts/probes/compare.py "$OUT/$p-$t.out" "$OUT/$p.ref" > "$OUT/$p-$t.cmp"; then
            echo "$p ($t): $(tail -1 "$OUT/$p-$t.cmp" | sed 's/^compare: //')"
        else
            cat "$OUT/$p-$t.cmp"
            FAILED+=("compare $p ($t)")
        fi
    done
done

# p10: the toolchain's f64 diagnostics, as the pin gives them.
if cyrius build scripts/probes/p10_f64_hygiene.cyr "$OUT/p10_f64_hygiene" > "$OUT/p10.build" 2>&1; then
    n=$(grep -c 'warning' "$OUT/p10.build")
    echo "p10_f64_hygiene: $n diagnostics (9 expected)"
    [ "$n" -eq 9 ] || FAILED+=("p10: $n diagnostics, not 9")
else
    FAILED+=("build p10_f64_hygiene")
fi
if cyrius build -D P10_EXPONENT scripts/probes/p10_f64_hygiene.cyr "$OUT/p10e" > "$OUT/p10e.build" 2>&1; then
    FAILED+=("p10: an exponent literal compiled")
else
    grep -qF "exponent notation is not supported in literals" "$OUT/p10e.build" || FAILED+=("p10: the exponent literal's error changed")
    echo "p10_f64_hygiene -D P10_EXPONENT: a compile error, as expected"
fi
# p11: names.
if python3 -I -B scripts/probes/p11_names.py > "$OUT/p11_names.out" 2>&1; then
    tail -1 "$OUT/p11_names.out"
else
    cat "$OUT/p11_names.out"
    FAILED+=("p11_names")
fi

if [ ${#FAILED[@]} -gt 0 ]; then
    printf 'probes FAILED: %s\n' "${FAILED[@]}"
    exit 1
fi
echo "probes: all green"
