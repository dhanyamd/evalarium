# PriML Oscillator campaign

Use PriML's native Oscillator substrate as the research workload. The native
substrate owns experiment execution, configuration, and numerical metrics.
Sagent owns hypothesis selection and coordination; Trackinizer owns the native
research records and evidence graph. Record this Evalarium campaign run as a
native Trackinizer Experiment, the same way PriML experiments are recorded,
and link nested PriML attempts to that outer Experiment.

Use the exact preflighted Trax executable `{{TRAX_EXECUTABLE}}` and the exact
Trackinizer skills listed by the harness. Do not resolve `trax` through PATH,
run an unrelated Python module, or use another graph.

Inspect the graph and select a parent recipe, then propose a real child
change with a prediction. Implement the child in the assigned PriML
checkout using native Configgle/PriML typed configuration or code. Follow
the `priml` skill to run the dotted child factory, and pass `--result-output`
pointing to a unique output JSON path.
Record the parent, exact source revision, proposed change, command, complete
output path, native result, and failure details. Do not invent metrics.

Do not merely repeat an existing recipe under a new seed and call that a new
idea. A seed or offset may be used as a matched replication after a meaningful
candidate change, but the change and its parent must be recorded first. Do not
invent Configgle fields or bypass PriML's typed configuration.

The run is bounded. Start useful work promptly, keep the swarm active while
time remains, and stop launching work early enough to drain active processes
and record their terminal states. Preserve exact logs and errors for failed or
partial native attempts.
