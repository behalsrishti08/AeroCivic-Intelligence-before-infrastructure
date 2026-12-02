# C-v0.2 execution implementation v1 (Sprint D8C), archived in Sprint D8E

Verbatim copies, taken before any D8E change, of the execution code that produced the D8D Dev-10 run
(`results/c2/run_C2_dev10_google_gemini-2.5-flash.json`) and the live probes. The ORIGINALS stay in `aam_baseline/` because they are listed in
`FROZEN_C2_PREREG.txt` (prompt, schema, validators) and are imported by the new runner; they were not edited. These copies are for provenance.
Known execution defects of this version (documented in docs/C_V0_2_DEV10_AUDIT.md): exit status 0 on an incomplete run; identical retry of a
truncated response; requests continue after HTTP 402; no run-level status; first-attempt usage not recorded per attempt.
