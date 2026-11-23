# CHOW TAPE test remix

CHOW TAPE alone on FX2, with NONE as the fallback and FILTER on FX1.
DJ EQ is omitted so the trained-model tables can use the stock X curve bank.
The fixture for `tools/verify/verify_chowtape.py`; see
[the module](../../../modules/chowtape/README.md) for controls and provenance.

**Experimental: local gates passed on 17 Oct 2026.** Both placed DSP payloads
match the standalone render; firmware menus/labels, dirty state and USB
enumeration pass under the local tools (the port defaults to MK I).
`make check REMIX=chowtape REMIXES=chowtape MODULES='CHOW TAPE'` exited 0;
the real-project gate skipped because no user project was configured.
No physical Octatrack test has been completed. One instance per core is the
declared pricing limit, not an enforced or hardware-qualified limit.
This remix is not included in core, inserts or bus.
