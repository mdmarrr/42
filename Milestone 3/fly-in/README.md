*This project has been created as part of the 42 curriculum by magomez-.*

# Fly-in

## Description

**Fly-in** is a turn-based drone fleet simulation written in Python. Its goal is to deliver every drone from a starting hub to a destination hub through a network of connected zones, using as few simulation turns as possible while respecting movement times and capacity constraints.

The input is a text file describing a graph: zones are vertices and bidirectional connections are edges. Some zones have special properties, such as a two-turn entry cost, higher priority during path selection, or complete inaccessibility. The simulator displays the fleet's progress turn by turn in the terminal.

## Features

- Parse and validate text-based maps, including zone and connection metadata.
- Represent the network with object-oriented Python classes.
- Find weighted routes using Dijkstra's algorithm, excluding blocked zones.
- Prefer routes through priority zones when comparing otherwise equivalent candidate routes.
- Simulate drone movements in discrete turns, including waiting and two-turn restricted-zone travel.
- Account for zone occupancy and connection traversal limits.
- Display movements and visual cues in the terminal.

## Instructions

### Requirements

- Python **3.10 or later**.
- `make` for the supplied Makefile targets.
- `flake8` and `mypy` for the required static checks (installed by the project's `install` target if configured accordingly).

### Install and run

From the repository root:

```bash
make install
make run
```

`make install` installs the configured project/development dependencies. `make run` starts the program through the repository's Makefile. The selected input map is determined by the current `main.py` configuration; check it before running a different example.

Additional required Makefile targets:

```bash
make debug
make clean
make lint
```

- `make debug` starts the Python debugger.
- `make clean` removes generated caches and temporary files.
- `make lint` executes the required `flake8` and `mypy` checks.

If running the entry point directly, use:

```bash
python3 main.py
```

**Note:** The exact command-line map selection and Makefile recipes should be checked against the final submitted files; they are not established by the available source snapshot.

## Map format

A map is a plain-text file containing the number of drones, a starting hub, an ending hub, ordinary hubs, and bidirectional connections.

```text
nb_drones: 2
start_hub: start 0 0 [color=green]
hub: middle 1 0 [zone=normal max_drones=1]
end_hub: goal 2 0 [color=yellow]
connection: start-middle
connection: middle-goal
```

Zone metadata:

| Key | Meaning | Default |
| --- | --- | --- |
| `zone` | `normal`, `priority`, `restricted`, or `blocked` | `normal` |
| `color` | Optional visual label | None |
| `max_drones` | Maximum simultaneous occupancy | `1` |

Connection metadata:

| Key | Meaning | Default |
| --- | --- | --- |
| `max_link_capacity` | Maximum simultaneous connection traversals | `1` |

Movement cost depends on the **destination** zone: `normal` and `priority` cost one turn; `restricted` costs two turns; `blocked` cannot be entered. Start and end hubs have unlimited occupancy. Comments start with `#`; blank lines are ignored.

The parser rejects invalid data, including duplicate names or connections, unknown zone types, invalid capacities, and connections to undefined zones, with a diagnostic identifying the offending input line and cause.

## Architecture

| Module / class | Responsibility |
| --- | --- |
| `Zone` | Represent a hub and its properties (name, coordinates, type, color, capacity). |
| `Connection` | Represent a bidirectional link and its traversal capacity. |
| `Network` | Hold the graph, drone count, start hub, and destination hub. |
| `MapParser` | Read map files, validate the input, and construct the network. |
| `ZoneType` | Define the supported zone categories. |
| `Pathfinder` | Compute weighted routes and apply path-selection preferences. |
| `Drone` | Track a drone's identity, position, destination, and in-transit status. |
| `Simulation` | Coordinate turn-based movements, occupancy, waiting, and arrival. |
| `TerminalColors` | Support terminal coloring for visualization. |

The code separates input validation, graph representation, pathfinding, simulation state, and presentation to keep each part independently understandable.

## Algorithm and implementation strategy

### 1. Graph construction and validation

`MapParser` reads each map directive, validates its fields, creates the corresponding zone and connection objects, and assembles the `Network`. Connections are bidirectional. Input validation happens before routing so invalid maps do not enter the simulation.

### 2. Weighted pathfinding

`Pathfinder` uses **Dijkstra's algorithm** to find low-cost routes in the network. Entering a normal or priority zone has cost 1; entering a restricted zone has cost 2. Blocked zones are excluded. When alternative paths have the same weighted cost, priority-zone preference is used as a tie-breaking criterion.

For an adjacency-list graph with a binary heap, a conventional implementation of Dijkstra takes **O((V + E) log V)** time and **O(V + E)** graph storage, where `V` is the number of zones and `E` the number of connections. Actual end-to-end complexity also depends on the number of route calculations and simulated turns; this bound describes the pathfinding algorithm, not the entire program.

### 3. Turn-by-turn fleet simulation

`Simulation` advances the fleet in discrete turns. Drones attempt to progress along available routes while respecting both kinds of capacity: the number of drones occupying a zone and the number traversing a connection. A drone may wait when an immediate move is unavailable. Departures free zone capacity for arrivals during the same turn.

A movement **into a restricted zone** takes exactly two turns. During transit the drone occupies the connection and cannot pause there indefinitely: it must arrive on the following turn. Drones reaching the final hub are delivered and no longer require scheduling.

### 4. Optimization scope and trade-offs

Dijkstra minimizes the weighted cost of a candidate route. Fleet-wide completion time is a different problem because congestion, waiting, and simultaneous movements affect the number of turns. The implementation uses weighted path selection together with a capacity-aware turn scheduler; it does **not** claim a proof of globally minimal makespan for every graph.

This separation keeps the route computation understandable and allows simulation decisions to account for traffic constraints. Runtime and memory usage depend on graph size, fleet size, and the number of simulated turns.

## Visual representation

The project uses terminal output to make routing decisions visible. Each simulated turn shows which drones move and where they go; zone colors can provide an additional visual distinction when supported by the terminal.

Movement tokens follow the project format:

- `D<ID>-<zone>` when a drone reaches a zone.
- `D<ID>-<connection>` when a drone is in transit along a connection toward a restricted zone.

Waiting drones are omitted from the movement line. This presentation makes the order of movement, bottlenecks, restricted-zone delays, and overall delivery progress easier to inspect.

## Example input and expected output

Using the sample three-zone map from **Map format**, one valid movement schedule is:

```text
D1-middle
D1-goal D2-middle
D2-goal
```

Both drones arrive after **3 turns**. The second drone waits at the start during the first turn because `middle` has a capacity of one. In the second turn, the first drone leaves `middle`, freeing space for the second drone to enter on that same turn. This is an **illustrative expected movement sequence**; the actual executable may add terminal colors, labels, or a summary.

## Validation and testing

The simulation should be checked against maps covering linear routes, forks, bottlenecks, priority zones, restricted-zone travel, blocked zones, and circular networks, as well as invalid input. The supplied benchmark maps provide reference turn counts for comparing fleet throughput, but reference targets do not by themselves establish correctness or global optimality.

Static checks required by the subject:

```bash
flake8 .
mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs
```


## Resources

- [Python documentation](https://docs.python.org/3/) — language, standard library, and development tools.
- [Python `heapq`](https://docs.python.org/3/library/heapq.html) — priority-queue concepts relevant to Dijkstra implementations.
- [PEP 8](https://peps.python.org/pep-0008/) — Python code style.
- [PEP 257](https://peps.python.org/pep-0257/) — docstring conventions.
- [mypy documentation](https://mypy.readthedocs.io/) — static type checking.
- [Dijkstra's algorithm](https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm) — weighted shortest-path algorithm.
- The **Fly-in** project subject from the 42 curriculum — format, constraints, scoring, and deliverable requirements.

### Use of AI

ChatGPT was used as a development aid to discuss the graph representation and class responsibilities, explore pathfinding and simulation strategies, review and revise Python code (including simulation logic), reason through capacity and multi-turn movement cases, suggest validation scenarios, and help prepare this README.

