# World agent prompt

Read shared skills on demand: `pcg-graph-composition`, `pcg-world-generation`, `pcg-playability`, `procedural-layout` (only triggered references).

Task: produce reusable native PCG graph `{{SCOPE}}/PCG_C09` for peripheral vegetation with fixed seed 909. Exclude the corridor `y=-400..400` and disks of radius 500 cm around start `(-3000,0)`, place `(0,0)` and relic `(1500,1000)`. Reuse verified existing vegetation meshes read-only; do not write shared deps or traverse junctions as write isolation. Provide exact PCGVolume placement/generation instructions using `PCGComponent.set_graph` followed by `PCGEditorSubsystem.execute_graph_instance` (protected `graph` property assignment fails), native graph node/edge evidence and generation evidence if possible without modifying any map. Do not substitute Python-spawned actors for PCG. Do not write outside `{{SCOPE}}`.
