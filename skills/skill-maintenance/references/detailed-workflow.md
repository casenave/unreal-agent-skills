
# Maintain shared skills

Canonical repository: `casenave/unreal-agent-skills` (public), default deployment branch `main`.

## When to use

At the end of a significant workflow, after a verified correction, or on an explicit request to learn/update skills, check for reusable lessons. Use this skill as soon as a broken instruction blocks work. A routine successful run without new information needs no change. Do not invent lessons or commit transient project status.

## Prepare an improvement

1. Identify the affected skill and fetch its current canonical version and related references. Prefer the current repository revision over stale conversation context. Inspect the current Unreal/tool version and actual schemas.
2. Record the observed failure or opportunity, reproducible conditions, tested procedure, evidence of results, and remaining limitations. Separate verified facts from hypotheses. If a proposed fix is untested, mark it explicitly; never upgrade it to validated based on tool acceptance alone.
3. Make the smallest generalizable edit. Preserve prior verified safeguards, user preferences and layout-aware input, licensing rules, and known limitations. Deduplicate conflicting advice; retain historical results in references when helpful.
4. Keep SKILL.md actionable and harness-neutral: use capability-based instructions, not a particular assistant, provider, model, UI or tool wrapper. Name Unreal-native tools when appropriate; discover actual schemas. Put client-specific recipes in references and mention conditions for using them. Avoid machine-specific paths, credentials, personal data, project assets, cache payloads and private logs. Keep references accessible through local files, a repository connector, or an authorized host-side file read; never require a particular harness.
5. Check name/description frontmatter, skill directory name, referenced files, portability, previous rules and examples. Run relevant tests where available. Record tests not run.

## Long runs and resumption

When a task spans many phases or risks tool-iteration caps, follow [bounded long-run checkpoints](long-run-checkpoints.md): batch independent reads, validate with deterministic scripts, save state and a checkpoint after each phase, prioritize critical evidence, and distinguish inherited results from new measurements.

## Publish without disrupting deployment

The synced main checkout is the canonical local source for physical Unreal skill deployments and any local harness links. Never switch branches there, edit it or the deployed skill copy directly, overwrite local changes, force push, or resolve conflicts blindly. Do not change the live Unreal project just to update skills. Native skill-management tools (including Hermes skill_manage) must not write to the published external skill directory; use the same separate worktree or repository connector workflow.

- With a repository connector: fetch main, create a unique topic branch, apply changes against current file versions, commit, and open a PR.
- With local Git: create a separate worktree from a freshly fetched origin/main (outside the deployed checkout), or use a separate clone. Create a unique branch, edit, review git diff, commit, push that branch and open a PR through the available GitHub interface. Never assume a CLI or credentials are installed.
- If contribution tools or permissions are missing, provide a precise proposed diff and report that it has not been published. Do not write to the deployed checkout as a fallback.

Use a branch/PR for each coherent change. In the PR include the lesson, before/after behavior, reproducible evidence, compatibility implications and known gaps. Require green structural checks and maintainer-authorized merge. Hosted structural CI runs on PRs. Run `scripts/Validate-Skills.ps1` and `python scripts/validate_catalog.py` locally where available, or equivalent checks; report actual results and anything not run. Do not change CI configuration without maintainer approval; avoid auto-merging unvalidated claims. If another agent changed the same content, re-read main and reconcile before merge. Never bypass repository rules.

## Automatic skill learning

Background skill reviewers may edit externally loaded skills without an interactive tool call. Keep their writable drafts separate from published skills. Review and reconcile useful changes against current upstream through the same branch and PR workflow.

## After merge

The deployment checkout on each Windows machine receives the merged main through the existing fast-forward-only sync, which also publishes verified ordinary skill files into the Unreal library when configured. Confirm revision and reload skills if the harness caches them. Do not assume a merge is already deployed or an existing session has re-read the instructions. Report the PR or commit, changes, evidence and any outstanding validation. If no reusable improvement was found, simply continue/end the user workflow.

## Upstream references, evaluation and distribution
Read docs/upstream-sources.md and docs/compatibility.md in the canonical repository when adapting community methods. Engine/project skills and live schemas establish native API availability; common skills establish the local workflow and guardrails. Do not copy unlicensed material; distinguish a source's own reported test from our engine test. Keep actual source revisions, independently written guidance and clear evidence status. For a meaningful change add or update an acceptance task in evals/tasks; use evals/README.md for controlled comparisons. Do not run mutation evals on a live shared project without permission. The deployment scripts use the entire skills tree: keep top-level directories named as their SKILL.md, no symlinks or external dependencies, and place documentation/eval scaffolding outside skills. Never write directly to a deployed copy.

## Reuse failure knowledge (source-supported, proposed)
When a failure recurs, search relevant skill references and any existing authorized local MCP call history for the same qualified tool, error signature, engine/plugin version and task intent. Distinguish schema, transport, permission, content, timeout and rendering failures. A matching message alone does not establish a matching cause. Before retrying an ambiguous mutation check actual state; before changing a workaround confirm current schemas and preconditions.
For useful new evidence retain a small sanitized record: tool/operation, version, symptom, relevant state, diagnosis, attempted correction, observed verification, limitation and next action. Reuse this in future sessions and propose only portable validated lessons through PR. Do not collect/request raw payloads, private asset contents, screenshots, credentials or transmit logs automatically; do not install a proxy or tracing server solely to use this guidance. The external unreal-mcp-proxy web documentation describes comparable history search and annotations; this is inspiration, not a deployed dependency.
