# Retail low-bridge SHP compatibility

Windows RA2 logs for LOBRDG01, 02, 03, 04, 08–13, 17 and 18 show
format 3, row 0, decoded width exactly one larger than declared crop,
at the final encoded token. Both odd and even crop widths are affected.

For LOBRDG followed by digits only, the stock art loader opts into a
bounded one-pixel terminal overflow workaround. The decoder consumes
the declared scanline bytes, removes only the extra terminal pixel,
and produces exactly the declared crop width. It logs affected rows.
Larger or nonterminal overflows and truncated payloads remain errors.
At that stage other art retained strict decoding. The diagnostic includes a short hex
tail of the failing scanline for further investigation.

This is an empirical workaround based on the supplied log, not a
verified general SHP encoding rule. Synthetic regressions cover
literal and zero-run endings, odd/even widths and loader opt-in.
Retail visual validation and bridge traversal/destruction remain open.

## Follow-up: original tree scanlines

A subsequent Windows run no longer reported LOBRDG errors but exposed
TREE19–24. The traceback included six exact encoded first scanlines;
each decodes to the declared width plus one, ending in a zero-run.
The common decoder now accepts only a single excess transparent pixel
at the final token, for any format-3 sprite, including even crop widths.
A nonzero terminal excess remains an error except for the earlier
low-bridge-specific option. Larger and nonterminal overflows remain
errors. Regression tests reproduce the six exact reported row payloads,
with synthetic remaining rows to check preservation of visible pixels
and scanline boundaries. Full retail file validation is still pending.
