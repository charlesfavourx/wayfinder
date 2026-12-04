# Wayfinder

**Turn a dependency graph into an execution plan you can explain.**

Wayfinder plans work with dependencies and shared resource pools. It computes an unlimited-resource critical path, then builds a deterministic schedule that respects resource capacities. A standalone Gantt report shows where time is spent and where resources delay work.

Use it to explore release pipelines, migration rehearsals, batch workloads, or any finite task graph with estimated durations.

## Try it

Python 3.9+; no runtime dependencies:

```sh
python -m wayfinder examples/release.json --html release-plan.html
python -m unittest discover -s tests -v
```

Open `release-plan.html` in a browser. It has no CDN or network dependency. A generated example also lives in [examples/release-plan.html](examples/release-plan.html). Optional installation: `python -m pip install .` adds `wayfinder`.

## Describe your work

```json
{
  "resources": {"runner": 2, "staging": 1},
  "tasks": [
    {"id": "build", "duration": 4, "resources": {"runner": 1}},
    {"id": "integration", "duration": 3, "depends_on": ["build"],
     "resources": {"runner": 1, "staging": 1}}
  ]
}
```

Durations and capacities are positive integers. Time units are abstract: choose minutes, hours, or another consistent unit. Tasks without resource requirements are limited only by dependencies. Nested resource names are not special; pool requirements are keyed by exact strings.

## What the report tells you

| Field | Meaning |
| --- | --- |
| `earliest_start` | Earliest start if resources were unlimited |
| `latest_start` / `slack` | Critical-path timing without resource constraints |
| `start` / `end` | Scheduled interval with resource limits |
| `resource_delay` | Delay relative to dependency-only earliest start, including propagated delays |
| `dependency_lower_bound` | Longest dependency-chain duration |
| `resource_overhead` | Scheduled makespan minus that dependency lower bound |
| `utilization` | Resource-unit time used divided by capacity × makespan |

## Scheduling policy

1. Validate IDs, dependencies, durations, and resource feasibility.
2. Topologically order the graph; report tasks blocked by a cycle if ordering fails.
3. Run forward/backward critical-path passes.
4. At each completion event, consider dependency-ready tasks by longest remaining path, then task ID.
5. Start each task that fits currently available resource capacity.

```mermaid
flowchart LR
    Input[Task graph + capacities] --> Validate[Validation + topological order]
    Validate --> CPM[Critical-path passes]
    CPM --> Schedule[Resource-constrained list schedule]
    Schedule --> JSON[JSON report]
    Schedule --> HTML[Standalone Gantt report]
```

Ten tests cover critical paths, cycle diagnostics, impossible requirements, deterministic ordering, escaped HTML, and generated DAGs. The generated tests check every scheduled dependency and resource capacity across 20 seeded graphs.

## Boundaries

This is a **planning heuristic**, not an optimizer or workflow executor. It does not prove a minimum makespan. Tasks are non-preemptive, resources have fixed capacity, all tasks are available at time zero subject to dependencies, and durations are known estimates. There are no calendars, deadlines, conditional branches, execution retries, or uncertainty intervals. Critical-path slack is computed without resource constraints. Cycle diagnostics include downstream blocked tasks, not just cycle members.

[Design decisions](DESIGN.md) · [Contributing](CONTRIBUTING.md) · MIT
