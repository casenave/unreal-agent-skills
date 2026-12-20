# VFX testing and isolation

## VFX testing and isolation
Use a dedicated level/project, fixed camera, collision floor and visible reference geometry. Verify actual active handles after a tick, not just component properties. Distinguish import, PIE, standalone and packaged tests. Benchmark baseline and multiple counts, verify active counts each sample, report median/P95 frame and CPU/GPU timings; do not infer memory or intrinsic engine superiority from unmatched effects. Stop only your own PIE/process.

