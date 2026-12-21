# Compact profiling analysis (source-supported pattern)

Use actual native profiler/Insights/CSV output for a representative authorized scenario. Resolve the file on the host that owns it. Prefer one reviewed parser for repeated captures, with explicit column, units, sample window and warmup exclusion; never assume a particular engine export schema. Use the same sampling procedure and percentile definition for both arms. Never mix game/render/GPU timings as if they were total frame duration, infer a bottleneck solely from FPS or average per-frame FPS. Preserve sample count and outliers. Missing or invalid sample columns, units or nonfinite values are errors, not zeros.

The optional pure standard-library script `scripts/summarize_frame_times.py` in this skill processes an already acquired CSV of frame durations (not an Unreal tool; no editor access or dependency). Review it, use an authorized execution surface with Python and the actual CSV path, and pass the exact observed column/unit. CSV with headers, one numeric duration per row, UTF-8/UTF-8-BOM. Example invocation after locating the skill root and approved CSV:
```sh
python scripts/summarize_frame_times.py frames.csv --column FrameTime --unit ms --warmup-rows 30 --budget-ms 16.6667
```
Column name, warmup and budget here are examples, not UE defaults. The script returns JSON sample count, median, P95/P99, mean/max/min in ms, optional budget exceedances. P95/P99 use linear interpolation at percentile position (n-1)*p; the budget is strictly exceeded when a sample is greater. It does not interpret Unreal CSV metadata/multi-header formats, classify bottlenecks or verify render quality. For unsupported exports use an approved parser or report the limitation. Compare compact summaries, retain raw data privately if authorized, verify gameplay and actual visuals separately.

Offline helper test: run `python evals/test_summarize_frame_times.py` from the skills repository (not an editor benchmark).

Inspired by reusable `ue_stat`/audit analysis in unreal-expert-skills, independently implemented; not a new local profiling benchmark.
