<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-11-no-stable-sort.md -->

> **Closed in cyrius 6.7.21; no longer an upstream row since sangha 2.0.3 (2026-12-24, cyrius 6.7.24).** `lib/sort.cyr`
> has the slice sort by total order this asked for, `f64_sort_stable(ptr, n, tmp)`, and `vec_try_select_nth` selects
> without aborting. sangha keeps `src/sort.cyr`, now on its merits: at M1 part 4 it became an introsort on inline keys,
> which needs no scratch where `f64_sort_stable` takes n words, sorts a window, selects on a slice, and is faster from
> 80 elements up (ADR-008's 2.0.3 amendment has the numbers).

## Also needed: sangha (2026-12-02, cyrius 6.7.18)

sangha needs a sort and select on a raw f64 slice by `f64::total_cmp`, and an integer slice sort. That covers Gini and
Lorenz (`sort_unstable_by(f64::total_cmp)`), the median and trimmed mean (`select_nth_unstable_by`), and clustering's
neighbour lists (`sort_unstable` on usize). Under total order, equal keys have equal bits, so stability doesn't
matter here. The gaps are the slice form (`vec_sort_by` takes a vec), a total-order comparison, and a selection that
doesn't abort on its k.

sangha's stand-in (probe 4, `sangha/docs/development/port-parity.md` §3) is a merge sort on the key
`w ^ ((w >>> 63) >> 1)` and a quickselect on the keys. It is identical to Python's `sorted` on 78 checks on three
targets, but it sorts 10⁶ doubles in 610 ms: a call and two key computations per comparison. A stdlib slice sort
with a key function (or a built-in f64 total order) would remove both the copy and the cost.
