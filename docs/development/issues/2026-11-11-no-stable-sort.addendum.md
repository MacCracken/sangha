<!-- Draft addendum: appended to cyrius/docs/development/issues/2026-11-11-no-stable-sort.md -->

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
