# Instrumented regression scenarios

## Instrumented regression scenarios
For complex gameplay read gameplay-authoring and game-production. Define an observable initial state, real input/action, expected game-state delta, timeout, failure and reset; repeat from a clean owned session and retain actual state/log baselines. If additional test-only instrumentation is authorized, prefer narrowly scoped probes that read or drive gameplay through normal contracts; compile them out of Shipping or otherwise ensure they are inaccessible to players. A direct state injection is not evidence that the actual controls work. Compare repeated runs and record failure versus blocked/not tested explicitly. The repository evals provide proposed acceptance tasks, not executed tests.
