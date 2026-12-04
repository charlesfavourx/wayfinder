import heapq
import html
import json
from dataclasses import dataclass


class PlanError(ValueError):
    pass


class CycleError(PlanError):
    def __init__(self, blocked):
        self.blocked = blocked
        super().__init__(
            "cycle blocks these tasks (including descendants): " + ", ".join(blocked)
        )


@dataclass(frozen=True)
class Task:
    id: str
    duration: int
    dependencies: tuple
    resources: dict


def _positive_integer(value):
    return type(value) is int and value > 0


def parse(document):
    if not isinstance(document, dict) or not isinstance(document.get("tasks"), list):
        raise PlanError("expected an object with a tasks array")
    capacities = document.get("resources", {})
    if not isinstance(capacities, dict) or any(
        not isinstance(k, str) or not _positive_integer(v)
        for k, v in capacities.items()
    ):
        raise PlanError("resource capacities must be positive integers")
    tasks = {}
    for raw in document["tasks"]:
        if not isinstance(raw, dict):
            raise PlanError("each task must be an object")
        ident = raw.get("id")
        if not isinstance(ident, str) or not ident.strip() or ident in tasks:
            raise PlanError("task IDs must be unique, nonempty strings")
        duration = raw.get("duration")
        if not _positive_integer(duration):
            raise PlanError("task durations must be positive integers")
        deps = raw.get("depends_on", [])
        if (
            not isinstance(deps, list)
            or any(not isinstance(d, str) for d in deps)
            or len(set(deps)) != len(deps)
        ):
            raise PlanError("depends_on must be a list of unique IDs")
        resources = raw.get("resources", {})
        if not isinstance(resources, dict):
            raise PlanError("task resources must be an object")
        for resource, amount in resources.items():
            if (
                resource not in capacities
                or not _positive_integer(amount)
                or amount > capacities[resource]
            ):
                raise PlanError(
                    f"task {ident}: invalid or unsatisfiable resource {resource}"
                )
        tasks[ident] = Task(ident, duration, tuple(deps), dict(resources))
    for task in tasks.values():
        for dep in task.dependencies:
            if dep not in tasks:
                raise PlanError(f"task {task.id}: unknown dependency {dep}")
    return tasks, capacities


def plan(document):
    tasks, capacities = parse(document)
    successors = {name: [] for name in tasks}
    indegrees = {name: len(task.dependencies) for name, task in tasks.items()}
    for task in tasks.values():
        for dep in task.dependencies:
            successors[dep].append(task.id)
    ready = [name for name, degree in indegrees.items() if degree == 0]
    heapq.heapify(ready)
    order = []
    while ready:
        name = heapq.heappop(ready)
        order.append(name)
        for child in sorted(successors[name]):
            indegrees[child] -= 1
            if indegrees[child] == 0:
                heapq.heappush(ready, child)
    if len(order) != len(tasks):
        raise CycleError(sorted(name for name, degree in indegrees.items() if degree))
    earliest = {}
    finish = {}
    for name in order:
        earliest[name] = max((finish[d] for d in tasks[name].dependencies), default=0)
        finish[name] = earliest[name] + tasks[name].duration
    lower_bound = max(finish.values(), default=0)
    latest = {}
    remaining = {}
    for name in reversed(order):
        latest[name] = (
            min((latest[c] for c in successors[name]), default=lower_bound)
            - tasks[name].duration
        )
        remaining[name] = tasks[name].duration + max(
            (remaining[c] for c in successors[name]), default=0
        )

    # Deterministic list scheduling: dependency readiness, longest remaining path,
    # then stable ID. This is a heuristic, not a globally optimal RCPSP solver.
    pending = set(tasks)
    completed = set()
    running = []
    usage = {name: 0 for name in capacities}
    intervals = {}
    now = 0
    while pending or running:
        candidates = sorted(
            (n for n in pending if set(tasks[n].dependencies) <= completed),
            key=lambda n: (-remaining[n], n),
        )
        for name in candidates:
            task = tasks[name]
            if all(
                usage[r] + amount <= capacities[r]
                for r, amount in task.resources.items()
            ):
                pending.remove(name)
                intervals[name] = {"start": now, "end": now + task.duration}
                for resource, amount in task.resources.items():
                    usage[resource] += amount
                heapq.heappush(running, (now + task.duration, name))
        if not running:
            raise PlanError("scheduler stalled")
        now = running[0][0]
        while running and running[0][0] == now:
            _, name = heapq.heappop(running)
            completed.add(name)
            for resource, amount in tasks[name].resources.items():
                usage[resource] -= amount
    rows = []
    for name in order:
        rows.append(
            {
                "id": name,
                "duration": tasks[name].duration,
                "depends_on": list(tasks[name].dependencies),
                "resources": tasks[name].resources,
                "earliest_start": earliest[name],
                "latest_start": latest[name],
                "slack": latest[name] - earliest[name],
                "critical": latest[name] == earliest[name],
                **intervals[name],
                "resource_delay": intervals[name]["start"] - earliest[name],
            }
        )
    makespan = max((row["end"] for row in rows), default=0)
    utilization = {
        name: (
            sum(t.duration * t.resources.get(name, 0) for t in tasks.values())
            / (cap * makespan)
            if makespan
            else 0
        )
        for name, cap in capacities.items()
    }
    return {
        "tasks": rows,
        "resources": capacities,
        "makespan": makespan,
        "dependency_lower_bound": lower_bound,
        "resource_overhead": makespan - lower_bound,
        "utilization": utilization,
        "algorithm": "longest-remaining-path list scheduling",
    }


def render_html(report):
    """Standalone, escaped Gantt report. No network, scripts, or CDN required."""
    escape = lambda value: html.escape(str(value), quote=True)
    span = max(report["makespan"], 1)
    rows = []
    for task in report["tasks"]:
        left = task["start"] / span * 100
        width = task["duration"] / span * 100
        critical = " critical" if task["critical"] else ""
        title = f"{task['id']}: {task['start']}–{task['end']}; slack {task['slack']}; resource delay {task['resource_delay']}"
        rows.append(
            f'<tr><th>{escape(task["id"])}</th><td class="track"><div class="bar{critical}" style="left:{left:.4f}%;width:{width:.4f}%" title="{escape(title)}">{task["start"]}–{task["end"]}</div></td><td>{task["slack"]}</td><td>{escape(", ".join(task["depends_on"]) or "—")}</td></tr>'
        )
    utilization = "".join(
        f"<li>{escape(name)}: {value:.0%}</li>"
        for name, value in report["utilization"].items()
    )
    return (
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Wayfinder · Execution plan</title>
<style>body{font:16px system-ui;background:#101923;color:#edf4fa;max-width:1100px;margin:50px auto;padding:20px}h1{font-size:42px}p{color:#b7c9d9}table{width:100%;border-collapse:collapse}td,th{padding:14px;text-align:left;border-bottom:1px solid #304253}.track{position:relative;width:60%;height:35px}.bar{position:absolute;top:12px;background:#246d8f;border-radius:5px;min-width:2px;height:26px;font-size:12px;line-height:26px;text-align:center;overflow:hidden}.critical{background:#a34237}small{color:#b7c9d9}code{color:#9bd9f8}</style>
<h1>Wayfinder</h1><p>A dependency-aware execution plan with bounded resource pools.</p>"""
        + f'<h2>{report["makespan"]} time units <small>· dependency lower bound {report["dependency_lower_bound"]} · resource overhead {report["resource_overhead"]}</small></h2><table><thead><tr><th>Task</th><th>Scheduled interval (0–{report["makespan"]})</th><th>Slack</th><th>Depends on</th></tr></thead><tbody>'
        + "".join(rows)
        + "</tbody></table><p>Red bars mark dependency-critical tasks. Slack is computed without resource constraints. Hover a bar for its timing. The schedule is a deterministic heuristic, not an optimality proof.</p><h2>Resource utilization</h2><ul>"
        + utilization
        + "</ul></html>"
    )
