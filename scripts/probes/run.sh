#!/usr/bin/env bash
# sangha — the M0 probes (port plan §4 steps 4 and 9; write-ups in docs/development/port-parity.md).
#
#   bash scripts/probes/run.sh            # build every probe, run each on x86_64 ELF, aarch64 (qemu) and PE (wine)
#
# Each probe has a Python reference (scripts/probes/<probe>.py: Rust's semantics read from source text, nothing run in
# Rust). A probe must build with no warning line on every target, print its "<probe>: done" line (a wine run can
# truncate its output under load and still exit 0), and agree with its reference on every "= " line
# (scripts/probes/compare.py: class A, a NaN matching any NaN). Targets run one at a time.
# Everything is written under build/probes/ (gitignored), never /tmp.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 2
OUT=build/probes
mkdir -p "$OUT"
FAILED=()

for p in p1_math; do
    if ! python3 -I -B "scripts/probes/$p.py" > "$OUT/$p.ref" 2> "$OUT/$p.ref.err"; then
        cat "$OUT/$p.ref.err"
        FAILED+=("reference $p")
        continue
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
        if [ "$rc" -ne 0 ] || ! grep -q "^$p: done" "$OUT/$p-$t.out"; then
            FAILED+=("run $p ($t): exit $rc, $(wc -l < "$OUT/$p-$t.out") lines")
            continue
        fi
        if python3 -I -B scripts/probes/compare.py "$OUT/$p-$t.out" "$OUT/$p.ref" > "$OUT/$p-$t.cmp"; then
            echo "$p ($t): $(tail -1 "$OUT/$p-$t.cmp" | sed 's/^compare: //')"
        else
            cat "$OUT/$p-$t.cmp"
            FAILED+=("compare $p ($t)")
        fi
    done
done

if [ ${#FAILED[@]} -gt 0 ]; then
    printf 'probes FAILED: %s\n' "${FAILED[@]}"
    exit 1
fi
echo "probes: all green"
