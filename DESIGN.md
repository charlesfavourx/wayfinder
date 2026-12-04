# Planner decisions

## Two timing models

Critical-path analysis answers a dependency question: what is the earliest finish with unlimited resources? List scheduling answers a capacity question: what schedule can this policy produce with the configured pools? Keeping both makes resource overhead visible without mislabelling a heuristic schedule as optimal.

## Event-driven scheduling

The scheduler advances to the next completion, releases every task ending at that instant, then considers ready tasks. It does not iterate over every possible tick, so large integer durations do not cause a proportional number of scheduling steps.

## Priority policy

Longest remaining dependency path is a useful deterministic preference, followed by task ID for stable ties. A task that does not fit is skipped while other ready tasks may start. This can reduce idle capacity but does not guarantee an optimal result; exact resource-constrained scheduling is a substantially harder problem.

## Validation and diagnostics

Duplicate IDs and dependency edges, missing dependencies, nonpositive durations, and demands above capacity fail before scheduling. Kahn's topological sort identifies a blocked set when cycles exist. This set may contain descendants; a future strongly connected component pass could isolate exact cycles.

## Reports

The HTML report contains escaped labels, numeric bar positions, CSS, and no executable JavaScript. JSON retains all timing fields for integrations. Reports use abstract time units to avoid quietly assuming a calendar or work schedule.

## Next work

Alternative priority policies, release dates, uncertainty simulation, and a solver-backed optional lower-bound comparison are natural extensions. None is implemented in this version.
