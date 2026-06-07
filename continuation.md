changes to the old aproaches:

Betweeness method used is current_flow_betweeness
The reapeted layout used is forceatlas2
Also i decided to not consider path conituity (angles between edges), the reason behind adding the path continuity is about a study that people more easily follow straighter paths, but in our case the graphs would have a tendency to make flatter visualisations, which would make ir harder to read

Some improvements to the old code:

now if a relaxation doesnt imporve the number of crossings, it is not applied but we apply the weight parameter and we pick another edge.

Main problems with the solution:
There was a consistent problem with a small number of nodes would fly far away from the rest of the graph (extreme outlier positions) which would cause the bounding-box normalization to squash all the other nodes into a tiny region — effectively making the layout useless.

New aporaches tried to solve this problem:

1. We tried applying midnodes so the relaxation effect woudb be smoother since we divide it into smaller pulls and pushes. (didnt seem effective)
2. nodes beyond the 95th percentile distance from the centroid are pulled back to that threshold distance, so outliers can't distort the normalization of the rest of the layout. (seemed very effective)

To try to improve the number of crossings in this solution:

One attempt thought was that standard force-directed layout treats the whole graph at once, so inter-cluster "bridge" edges pull communities together and the initial layout has clusters tangled up with each other, giving the relaxation algorithm a poor starting point with many crossings.

use_multilevel solved this by first coarsening the graph into its communities, laying those out globally with ForceAtlas2 to get good cluster positions, then laying out each cluster locally in isolation around its centroid — so the initial layout already has clusters separated before edge relaxation even starts.

Problems of this our relaxations aproach:
I think with this repetition of force atlas2 on every relaxation step the final graph layout is more defined by the forceatlas it self then by relaxing the edges.

rules for writing the new paper:
I want to write a paper in continuation to the old_document.md paper. for the introduction: Rewrite it fresh, but you can follow the same logical flow
Cite the prior paper naturally: "[X et al., 2023] introduced this problem in the context of..."
Your intro should also motivate why your new approach improves on theirs — so it will naturally differ
You can be explicit: "We build on the framework of [X], extending it to handle..."

For Problem Formulation / Preliminaries
This is where most people struggle. The right approach:

Notation and definitions: rewrite in your own words; if you use the same notation, that's fine — notation isn't copyrightable, prose is
Be explicit about the source: "We follow the problem setup of [X et al.]" or "Using the formulation from [X]..." — this is academically honest and expected
Only include what your paper needs — don't copy a whole section just because it was in the prior paper; trim to what's essential for your contribution
