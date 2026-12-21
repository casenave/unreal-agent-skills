# Compact profiling analysis (source-supported)

Analyze genuine authorized native profiler/Insights/CSV data on the correct host. Reuse a reviewed parser with exact column/unit, matching sampling window, warmup and percentile convention; preserve counts/outliers. Errors for missing/nonfinite data, not zeros. Do not mix thread/GPU timings with total frame duration or infer cause from FPS alone.

Optional standard-library helper, from the skill root; input is an acquired UTF-8/BOM CSV with headers and numeric durations:
```sh
python scripts/summarize_frame_times.py frames.csv --column FrameTime --unit ms --warmup-rows 30 --budget-ms 16.6667
```
Review script first. Arguments are examples, not UE defaults. JSON: count, min/mean/median/P95/P99/max in ms, optional strict budget exceedances. Percentile interpolation at (n-1)*p. No multi-header/metadata parsing, editor access, bottleneck diagnosis or visual verification. Use an approved parser or report unsupported formats. Keep raw data private; verify gameplay/visuals separately.

Offline test from repo root: `python evals/test_summarize_frame_times.py`. Source: `docs/upstream-sources.md` (independent implementation inspired by external reusable analyzer); no engine benchmark.
