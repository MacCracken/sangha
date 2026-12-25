<!-- Draft addendum: appended to bayan/docs/development/issues/2026-11-14-json-value-parse-is-15-to-25-ns-per-byte.md -->

> **Closed in bayan 1.11.2 (2026-12-24, sangha 2.0.3, cyrius 6.7.24, whose bayan is 1.11.7).** The issue's own case, a
> long string, is 8.8 times faster by bayan's measurement. The number-dense documents below gained less. Built with
> each toolchain and run alternating on one core of a loaded machine (min of 400 passes; the table below was taken on
> a quiet one): the network 465 → 296 µs, the integers 406 → 250 µs, the floats 482 → 279 µs, the empty arrays
> 279 → 179 µs. The tree takes 8 to 40 arena bytes a byte of text, where it took 28 to 66.

## Also seen: sangha (2026-12-03, bayan as vendored by cyrius 6.7.18): 175–285 ns a value in number-dense documents

sangha's M3a ports `SocialNetwork`, whose JSON is mostly numbers:
`{"node_count":100,"edges":[[[99,1.0],[98,1.0],…],…]}`. Those documents cost bayan about 70 ns a byte, three to five
times this issue's measurements. The cost goes per value, not per byte, so short values make a dense document
expensive.

`bayan_json_v_parse_buf_a` into an `arena_allocator(16 MiB)` reset after each parse, 2,000 parses each, two runs
(x86_64, at load 4.5: another job was running):

| Input | Per parse | Per byte | Per value |
|---|---|---|---|
| a 100-node network: 400 `[j,1.0]` pairs in 100 arrays (3,788 bytes) | 271–276 µs | 72–73 ns | about 200 ns (1,301 values) |
| 1,000 integers `0`…`999` in one array (3,891 bytes) | 228–230 µs | 58–59 ns | 228 ns |
| 1,000 floats `0.5` in one array (4,001 bytes) | 283–286 µs | 71 ns | 283 ns |
| 1,000 empty arrays `[]` in one array (3,001 bytes) | 175–176 µs | 58 ns | 175 ns |

An empty array costs almost as much as a number. That points at the per-value overhead (the cell, the vec, the
allocator's vtable call) more than at number parsing. The tree also takes 28–66 arena bytes per byte of such text
(29 for the network, 66 for the empty arrays). sangha's reader sizes its arena by that, so that it parses once
(`sangha/docs/adr/007-serde-compatible-json.md`, M3a's amendment).

For scale, sangha's whole read of that network, through its pre-pass, bayan and its own validation, takes 381 µs. Of
that, 275 µs is bayan's parse. sangha reads every network document through bayan, and so will its trust networks
(M5).

The program: the issue's own reproduction with these inputs. The first one is built by:

```cyrius
var sb = str_builder_new();
str_builder_add_cstr(sb, "{\"node_count\":100,\"edges\":[");
var i = 0;
while (i < 100) {
    if (i > 0) { str_builder_add_cstr(sb, ","); }
    str_builder_add_cstr(sb, "[[");
    str_builder_add_cstr(sb, str_data(str_from_int((i + 99) % 100)));
    str_builder_add_cstr(sb, ",1.0],[");
    str_builder_add_cstr(sb, str_data(str_from_int((i + 98) % 100)));
    str_builder_add_cstr(sb, ",1.0],[");
    str_builder_add_cstr(sb, str_data(str_from_int((i + 1) % 100)));
    str_builder_add_cstr(sb, ",1.0],[");
    str_builder_add_cstr(sb, str_data(str_from_int((i + 2) % 100)));
    str_builder_add_cstr(sb, ",1.0]]");
    i = i + 1;
}
str_builder_add_cstr(sb, "]}");
```
