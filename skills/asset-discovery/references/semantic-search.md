# Native semantic asset search (UE 5.9; source-supported, untested locally)

Use only if the experimental Semantic Search/Toolset is enabled, configured and authorized. Discover live schemas. Ranked text/similar-asset search covers indexed supported project meshes, materials, textures and Blueprints, not all project files or external catalogs.

1. Batch specific queries by role, silhouette, period, materials, wear, scale and palette (e.g. weathered timber-framed house). Filter by class/path if supported; find variants of a good known asset. Reuse the shortlist, not a catalog dump.
2. Keep typically 3–6 plausible candidates per role; compare genuine previews, favor coherent kits. Verify actual object/class, bounds/pivots, materials, collisions and licenses. Rank/caption is neither visual nor licensing proof.
3. On empty results check index coverage/status, provider and query; fall back to ordinary registry/cache/catalog search. Asset-first and licensing gates remain mandatory.

Setup boundary: Epic documents OpenAI-compatible vision captioning (`/chat/completions`) and embeddings (`/embeddings`), configured vector dimension and DDC cache; uncached entries may need both calls. Local endpoint compatibility is untested. Before setup verify destination, compatibility, privacy/license and cost: thumbnails/metadata may leave the host; keys may be stored in plaintext. Never expose keys or send assets to unapproved providers. Plugin/settings changes, restarts, model installation and indexing require explicit permission. Start with a small authorized folder; report uncovered types/paths.

Sources: `docs/upstream-sources.md` (Epic Semantic Search and PCG/LLM guide).
