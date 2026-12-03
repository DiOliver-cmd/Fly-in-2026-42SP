*This project has been created as part of the 42 curriculum by dilferre.*

# Fly-In

## Description

Fly-In is a drone traffic simulator built around a graph routing problem. A
map describes a network of zones connected by bidirectional links. Every drone
starts at a common `start_hub` and must reach a common `end_hub`, while the
simulation enforces zone types, zone capacities, link capacities and
simultaneous movement.

The goal is to produce a valid movement timeline and keep the **makespan** as
small as possible. The makespan is the number of the last turn in which any
drone moves; a smaller makespan means the fleet finished sooner. A solution is
valid only when every drone follows existing connections, respects every
capacity on every turn, and arrives at the end hub. Waiting is allowed and is
often required to avoid collisions at bottlenecks.

The project has four layers:

1. a strict parser and validator for the map format;
2. a custom graph and reachability check;
3. a space-time planner that reserves zones and links turn by turn;
4. a simultaneous simulator plus two visualizers (ANSI terminal and optional
   Tkinter GUI).

The machine-readable movement lines are always written to standard output,
while the human-oriented visualizations are written to standard error or to a
graphical window. This keeps the required output clean and scriptable.

## Instructions

### Requirements

- Python 3.10 or newer.
- `make` for the convenience targets.
- `flake8`, `mypy` and `pytest` for the checks. `make install` installs them
  with `pip`.
- Tkinter is **optional** and only needed for the graphical viewer. On Debian
  and Ubuntu it is a system package, `python3-tk`, not a regular `pip`
  dependency.

### Quick start

```bash
make install
make run
```

`make run` uses `maps/easy/01_linear_path.txt` by default. The movement lines
go to standard output. When standard error is an interactive terminal, the
ANSI timeline is also drawn there automatically.

The entry point can be called directly as well:

```bash
python3 fly_in.py maps/easy/01_linear_path.txt
python3 fly_in.py maps/medium/03_priority_puzzle.txt --render
python3 fly_in.py maps/hard/01_maze_nightmare.txt --gui
```

### Make targets

| Target | What it does |
| --- | --- |
| `make help` | Shows the built-in help. This is the default target. |
| `make install` | Installs `flake8`, `mypy` and `pytest` with `pip`. |
| `make run` | Runs the simulator and prints the movement lines. |
| `make render` | Runs the simulator and forces the ANSI visualization. |
| `make gui` | Opens the Tkinter viewer. Tries to install `python3-tk` when possible. |
| `make debug` | Runs the simulator under `pdb`. |
| `make test` | Runs the `pytest` suite. |
| `make lint` | Runs `flake8` plus `mypy` with the flags required by the subject. |
| `make lint-strict` | Runs `flake8` plus `mypy --strict`. |
| `make memcheck` | Runs a repeated-pipeline memory-leak check. |
| `make clean` | Removes Python and tool caches. |

The `MAP` and `PYTHON` variables are described under Variables below.

### Map aliases

Short aliases can be passed as an extra goal, which makes the commands easier
to type. The first recognized alias selects the map; an explicit `MAP=` value
takes priority.

| Alias | Map file | Drones | Makespan |
| --- | --- | ---: | ---: |
| `linear` | `maps/easy/01_linear_path.txt` | 2 | 4 |
| `fork` | `maps/easy/02_simple_fork.txt` | 4 | 4 |
| `capacity` | `maps/easy/03_basic_capacity.txt` | 4 | 4 |
| `trap` | `maps/medium/01_dead_end_trap.txt` | 5 | 8 |
| `loop` | `maps/medium/02_circular_loop.txt` | 6 | 10 |
| `puzzle` | `maps/medium/03_priority_puzzle.txt` | 5 | 6 |
| `maze` | `maps/hard/01_maze_nightmare.txt` | 8 | 13 |
| `hell` | `maps/hard/02_capacity_hell.txt` | 12 | 16 |
| `ultimate` | `maps/hard/03_ultimate_challenge.txt` | 15 | 26 |
| `challenger` | `maps/challenger/01_the_impossible_dream.txt` | 25 | 43 |

Examples:

```bash
make run puzzle
make render hell
make gui maze
make gui challenger
make debug loop
```

The ten maps above are the reference maps used by the regression tests. The
evaluation maps used by the school may differ from these files. The parser is
not limited to the reference set: it accepts any map that follows the subject
grammar, so extra or replacement maps can be passed directly by path.

### Variables

Two Makefile variables control the commands:

- `MAP=<file>` overrides the map path. It takes priority over a map alias.
- `PYTHON=<bin>` selects the interpreter used by every target. The default is
  `python3`.

Examples:

```bash
make run MAP=maps/easy/02_simple_fork.txt
make run PYTHON=python3.11
make render hell PYTHON=python3.11
```

### Command-line flags

`fly_in.py` accepts one map path plus the following optional flags:

- `--render` forces the ANSI visualization on standard error, even when the
  stream is not a terminal.
- `--gui` opens the Tkinter window after the movement lines are printed.

Both flags may be combined. In that case the GUI opens first, and because the
Tk main loop blocks until the window is closed, the ANSI view is emitted only
after the window closes. Unknown flags, duplicate flags or a missing map path
produce a short usage message and exit code 1.

### Tkinter is optional

Tkinter is not imported when `gui.py` is imported: the actual
`import tkinter` happens inside `gui.run_gui`, only when a window is about to
open. `fly_in.py` imports the `gui` module at the top of the file, but that
does not import Tkinter either. On a machine without Tkinter, use `make run`
or `make render` to get the ANSI view in the terminal.
`make gui` calls `scripts/ensure_tk.sh`, which tries to install the system
package `python3-tk` when running as root or when passwordless `sudo` is
available. When that is not possible, the script explains that `python3-tk`
requires administrator privileges and points back to `make run`.

## Resources

### References (no Wikipedia)

#### Graphs, BFS, DFS, Dijkstra and A*

- [Diestel, *Graph Theory*](https://diestel-graph-theory.com/)
- [Dasgupta, Papadimitriou and Vazirani, *Algorithms*, ch. 4](https://people.eecs.berkeley.edu/~vazirani/algorithms/chap4.pdf)
- [MIT OCW 6.006, Introduction to Algorithms](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/)
- [MIT OCW 6.006, lecture notes](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/pages/lecture-notes/)
- [MIT OCW 6.006, BFS](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/resources/mit6_006s20_lec9/)
- [MIT OCW 6.006, Dijkstra](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/resources/mit6_006s20_lec13/)
- [CP-Algorithms, BFS](https://cp-algorithms.com/graph/breadth-first-search.html)
- [CP-Algorithms, Dijkstra](https://cp-algorithms.com/graph/dijkstra.html)
- [CP-Algorithms, Dijkstra for sparse graphs](https://cp-algorithms.com/graph/dijkstra_sparse.html)
- [Dijkstra (1959), A note on two problems in connexion with graphs](https://link.springer.com/article/10.1007/BF01386390)
- [Hart, Nilsson and Raphael (1968), A Formal Basis for the Heuristic Determination of Minimum Cost Paths](https://ieeexplore.ieee.org/document/4082128)
- [MIT 6.4110, L08 Search](https://airr.mit.edu/_static/spring26/lectures/lec08/L08-Search.pdf)
- [McGill COMP-424, Informed Search](https://www.cs.mcgill.ca/~dprecup/courses/AI/Lectures/ai-lecture03.pdf)
- [Russell and Norvig, *Artificial Intelligence: A Modern Approach*](https://aima.cs.berkeley.edu/)

#### MAPF, Cooperative A*, CBS and PBS

- [Silver, Cooperative Pathfinding, AIIDE 2005](https://ojs.aaai.org/index.php/aiide/article/view/18726)
- [Silver, Cooperative Pathfinding, PDF](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf)
- [Stern et al., MAPF: Definitions, Variants, and Benchmarks, AAAI 2019](https://cdn.aaai.org/ojs/18510/18510-77-22026-1-2-20210717.pdf)
- [Sharon et al., Conflict-Based Search for Optimal Multi-Agent Pathfinding, Artificial Intelligence 219 (2015)](https://doi.org/10.1016/j.artint.2014.11.006)
- [Conflict-Based Search, PDF AAAI 2012](https://cdn.aaai.org/ojs/8140/8140-13-11667-1-2-20201228.pdf)
- [Ma et al., Searching with Consistent Prioritization for MAPF, AAAI 2019](https://doi.org/10.1609/aaai.v33i01.33017643)
- [Priority-Based Search, PDF](https://www2.cs.sfu.ca/~hangma/pub/aaai19a.pdf)
- [Erdmann and Lozano-Pérez, On Multiple Moving Objects (1987)](https://dl.acm.org/doi/10.1007/BF01840371)
- [Ford and Fulkerson, Constructing Maximal Dynamic Flows from Static Flows (1958)](https://doi.org/10.1287/opre.6.3.419)

#### Python and project

- [Python `heapq` documentation](https://docs.python.org/3/library/heapq.html)
- [Python `enum` documentation](https://docs.python.org/3/library/enum.html)
- [Python `dataclasses` documentation](https://docs.python.org/3/library/dataclasses.html)
- [Python `sys.exit` documentation](https://docs.python.org/3/library/sys.html#sys.exit)
- [Python `argparse` documentation](https://docs.python.org/3/library/argparse.html)
- `Guias/ORIENTACAO.md` and `Guias/TAREFAS_MANDATORIO.md` (project guides, on the `Guias` branch)
- `maps.tar.gz` (original map bundle, extracted into `maps/`); see `maps/README.md`
- Challenger map: `maps/challenger/01_the_impossible_dream.txt`

### How AI was used

AI assistance came from OpenCode, an AI coding assistant used inside the
editor. It worked as a pair-programming and review partner, not as an
unreviewed source of truth. Concrete examples include:

- using OpenCode to discuss the design of the space-time search and the
  reservation table, then checking the proposed state transitions against the
  simulator's validation rules;
- asking OpenCode to review the edge-case tests for idle turns, broken output
  streams, invalid map metadata and missing Tkinter, and then running them.

OpenCode also helped draft and refactor code, type hints and documentation.
Every suggestion was read, adapted and validated by the human author by
running the full test suite, `flake8`, `mypy --strict` and the official map
regressions. The human author is responsible for the final design, the
correctness of the implementation and all submitted content.

## Algorithm & Implementation Strategy

### Reusable loading pipeline

`loader.py` exposes `load_map(path)`, the single pipeline shared by the CLI
(`fly_in.py`) and the GUI (`gui.py`). It runs the full sequence
`parse -> reachability -> plan -> simulate` and returns the `Network` plus the
simulated turns. Keeping this pipeline in one place guarantees that the
terminal view and the graphical view always operate on identical, validated
data.

### Parsing and validation

`parser.py` reads a UTF-8 map file and validates it strictly before any
routing happens. The first significant directive must be `nb_drones`. Zones
are declared as `start_hub`, `end_hub` or `hub`, with optional metadata such
as `[zone=priority color=blue max_drones=2]`. Connections are declared as
`connection: a-b` with an optional `[max_link_capacity=N]`.

Validation rejects malformed metadata, duplicate keys, duplicate zone names,
duplicate coordinates, duplicate connections, unknown zones, self-connections,
invalid zone types, non-positive capacities, missing start or end hubs, and
unknown directives. Errors carry the source line number, which makes bad maps
easy to fix.

### Custom graph

`models.py` stores the network adjacency in `Network._adjacency`, alongside
the zones and connections. `graph.py` implements the reachability layer on
top of that structure: a breadth-first search checks whether the end hub is
reachable from the start hub while ignoring blocked zones, and `ensure_path`
raises `NoPathError` early, before planning, when the map is disconnected.
Connections are bidirectional and each one is keyed by the sorted pair of
endpoints. No third-party graph library is used.

### Space-time search

`pathfinder.py` searches a state space whose states are pairs
`(zone, turn)`. This is necessary because two drones may pass through the same
zone at different times, and a restricted link occupies an intermediate turn.

The search uses `heapq` as a priority queue ordered by
`(turn, non_priority_cost, zone)`. For every state it considers:

- **waiting** in the same zone for one turn;
- **moving** to a neighbor, arriving after the target zone's traversal cost.

`best` keeps the lowest secondary cost found for each `(zone, turn)` state,
and `settled` prevents reprocessing. The secondary cost counts non-priority
transitions so that, for the same arrival turn, priority zones are preferred. Restricted moves check
the link at the intermediate turn and the target zone at the arrival turn.

When the end hub is reached, parent links are walked backwards to rebuild the
route, including a link step at the intermediate turn of a restricted
transit. A per-drone horizon bounds the search; if no route is found it is
doubled (up to a safe limit) before giving up. This avoids an unbounded search
on impossible or very tight maps.

### Reservation table

`reservations.py` provides a `ReservationTable` that records how many times
each zone and each link is used on each turn. `can_use_zone` and
`can_use_link` enforce zone capacity and connection capacity. The start and
end hubs are unlimited, and special zones have unlimited capacity.
`reserve_route` records every step plus the link implied by each normal move,
so later drones cannot create a conflict at a turn that is already taken.

### Sequential prioritized planning

`plan_fleet` plans one drone at a time in ascending drone-id order. Each route
is computed against the reservations of all previously planned drones and is
then added to the table. This is a deterministic, prioritized sequential
planner: it is fast and easy to reason about, but it is not a globally optimal
fleet optimizer. The priority ordering plus the space-time search produce the
reference makespans while keeping the implementation predictable.

### Simultaneous simulation

`simulation.py` re-validates the routes independently of the planner. It
checks the route count, identifiers, start at turn 0, end at the end hub,
strictly increasing turns and every transition (normal adjacency, restricted
departure, restricted arrival). It then re-checks all zone and link
capacities across the whole fleet.

Finally it expands the routes into `Turn` objects numbered from 1 to the last
arrival. Turns with no movement are kept as empty turns so the timeline stays
synchronized, and a deadlock is reported if too many consecutive idle turns
occur. `output.py` formats each non-idle turn as `D<id>-<zone>` tokens
(restricted transits use `D<id>-<a>-<b>`), while drones that wait are simply
omitted from that turn's line.

### Costs and capacities

| Zone type | Cost | Meaning |
| --- | ---: | --- |
| `normal` | 1 | Standard zone, ordinary move. |
| `priority` | 1 | Same cost as normal, preferred by the secondary search cost. |
| `restricted` | 2 | Entering takes two turns; the link is occupied on the intermediate turn. |
| `blocked` | none | Cannot be entered at all; ignored by reachability. |

- **Zone capacity** (`max_drones`) limits how many drones may occupy a zone
  at the same turn. The start hub, the end hub and special hubs are unlimited.
- **Link capacity** (`max_link_capacity`) limits how many drones may traverse
  the same connection at the same turn. Missing metadata defaults to 1.

### Complexity

Let `V` be the number of zones, `E` the number of connections, `H` the search
horizon and `D` the number of drones.

- Parsing and validation: `O(V + E)`.
- Reachability BFS: `O(V + E)`.
- One space-time search: `O((V + E) H log(V H))` in the worst case, because
  up to `V * H` states are settled and each edge relaxation touches the heap.
- Fleet planning: repeated once per drone, with horizon doubling, so roughly
  `O(D * H * (V + E) * log(V H))` in the worst case.
- Simulation and formatting: `O(total steps + total turns)`.
- Memory: `O(V H + E H)` for distance maps and reservations, plus the route
  storage.

In practice the horizons and maps are small, so the planner runs well under a
second for the ten reference maps.

## Visual Representation

### ANSI terminal view

`renderer.py` produces a compact colored timeline on a text stream. By
default that stream is standard error, so the required movement lines on
standard output stay byte-for-byte clean. `--render` / `make render` force
colors on; without the flag, colors are enabled only when the target stream
reports itself as a terminal.

The view contains:

- a header with the route (`start → end`), the drone count and the title;
- a rule sized to the terminal, bounded between 20 and 100 columns;
- one line per turn, prefixed with `T<number>`, containing `D<id>→zone`
  tokens colored by the zone's declared color;
- restricted transits shown as `D<id>⇢a↔b`, with a dashed arrow and both
  endpoint colors;
- an explicit idle marker (`· idle`) for turns without moves;
- a legend grouping used zones by color word, with zone-type and capacity
  notes (priority, restricted, blocked, shared capacities);
- a final `Makespan: N turns` line, rendered as `Makespan: 1 turn` when there
  is exactly one turn.

Known color words map to a fixed 256-color palette. Unknown words are hashed
deterministically into the palette, so the same map always renders the same
way. Rendering errors from a closed or broken stream are swallowed, so a
visualization problem never fails a valid run.

Zone state is conveyed by more than color: the legend reports zone types and
capacities, restricted transits use the dashed arrow token, and blocked zones
cannot appear as arrivals. This helps correlate the visual with the routing
rules without changing the machine-readable output.

### Tkinter GUI

`gui.py` provides an optional graphical viewer. Importing `gui` does not
import `tkinter`; the toolkit is loaded inside `run_gui` only when a window is
about to open. `--gui` / `make gui` opens a window after the movement lines
have been printed.

The window contains:

- a header with `FLY-IN`, the route and the drone count;
- a large canvas (1000 by 700 pixels) with a faint dot grid;
- zones projected from their map coordinates onto the canvas;
- connections drawn as soft lines between zone centers;
- zones filled with their declared colors, with deterministic fallback colors
  for unknown words;
- visual cues for zone types: a star for priority, a dashed violet outline for
  restricted, a red X for blocked, plus green/red rings and `START`/`END`
  captions for the special hubs;
- collision-free labels with leader lines for dense maps;
- numbered drones drawn as dark circles with an amber border, fanned out when
  several drones share the same position;
- a legend below the map and a `Makespan: N` indicator;
- a control bar with `Anterior` (previous), `Play`/`Pause` and `Próximo`
  (next), plus a `T current/makespan` turn counter. The button labels are in
  Portuguese, matching the interface.

Playback advances the timeline every 700 ms and stops at the end. `Anterior`
and `Próximo` pause playback and move one turn at a time. Closing the window
cancels pending timers cleanly.

Startup errors are reported without a traceback. A missing toolkit produces
`GUI requires tkinter (install python3-tk)`; a missing display produces
`cannot open window (no display)`. The command-line wrapper catches these as
`GuiError` and prints a short error message with exit code 1.

### Selecting a map inside the GUI

The GUI includes an in-window map selector so a run can be explored without
returning to the terminal. The header holds a read-only `ttk.Combobox`
labelled `Mapa` and 34 characters wide. Its values come from `gui.list_maps`,
which scans the repository `maps/` directory recursively for `*.txt` files,
converts each path to a sorted POSIX-style label without the suffix (for
example `easy/01_linear_path`) and returns `(label, path)` pairs. In this
repository it finds the ten reference maps; any additional valid `.txt` map
placed under `maps/` would appear automatically. When the active map is one of
the discovered entries it is preselected when the window opens; otherwise the
combobox starts empty.

Selecting another entry pauses playback and calls `_reload_state`, which
delegates to `loader.load_map` (`parse -> reachability -> plan -> simulate`).
On success the window swaps in the new network and turns, resets the animation
index to 0 so the viewer restarts at the first displayed turn, recomputes the
coordinate projection and label placement, refreshes the header subtitle and
the `Makespan: N` indicator, writes `Carregado: <label>` to the status line
and redraws the canvas and legend.

If loading fails, `_on_map_selected` catches `OSError`, `ParseError`,
`NoPathError`, `PlanningError` and `SimulationError`, shows an inline red
status message `Erro ao carregar <label>: <reason>`, restores the combobox to
the previously active label and keeps the old network and view. No traceback
is shown. The status line sits below the controls and reports both successful
loads and errors.

This makes the viewer a small interactive workbench: the same window can
compare an easy map with a hard one, inspect how capacities change timing, and
jump between reference scenarios without restarting the process.

### How this improves the experience

The two views serve different needs. The ANSI timeline is fast, dependency-free
and ideal over SSH or inside a terminal; it preserves the clean stdout contract
required by the subject. The GUI is better for understanding movement and
conflicts: colors, zone shapes, drone positions and playback make bottlenecks
and timing issues obvious at a glance. The map selector removes the usual
edit-run-edit loop, and the consistent error handling keeps both views
friendly when a map or the environment is not ready.

## Example input and output

### Input

A small map with one bottleneck zone whose capacity is one:

```text
nb_drones: 2

start_hub: start 0 0 [color=green]
hub: middle 1 0 [color=blue max_drones=1]
end_hub: goal 2 0 [color=red]

connection: start-middle
connection: middle-goal
```

### Output

```text
D1-middle
D1-goal D2-middle
D2-goal
```

Each line is one turn. On turn 1 only drone 1 moves because drone 2 is waiting
at the start hub; waiting drones are omitted from the line. Drone 1 reaches
the goal on turn 2 while drone 2 enters the bottleneck, and drone 2 reaches the
goal on turn 3. The makespan is 3. A fully idle turn would still occupy one
line, an empty one, so turn numbers are never ambiguous.

## Team & Project Management

### Team

This is an individual project by **Dilaine Oliveira** (`dilferre`). The same
person covered the main roles:

- **Developer:** parser, graph, planner, simulator, output and renderer.
- **GUI developer:** canvas projection, drawing, animation controls and the
  optional Tkinter integration.
- **Tester and reviewer:** unit tests, regression maps, edge cases and manual
  review.
- **Technical writer:** this README, map notes and usage examples.
- **Maintainer:** Makefile targets, CI workflow and repository hygiene.

### Planning

Work was split into phases and tracked with GitHub issues and pull requests.
Each phase had a focused branch and a PR into `main`. The phases covered the
parser and models first, then the graph and planner, then simulation and
output, and finally the renderers, tests, documentation and GUI improvements.
Keeping each PR small made review easier and kept `main` runnable.

### What worked

- Building the strict parser and domain models before the planner made later
  bugs much easier to locate.
- Separating planning, simulation and rendering kept each layer testable in
  isolation.
- Regression tests pinned the expected makespan of every reference map and
  caught accidental changes immediately.
- Running `flake8`, `mypy --strict` and `pytest` locally before every PR kept
  the CI job green.
- The ANSI renderer and the GUI share the same data, so a planning fix is
  visible in both views.

### What to improve

- The sequential prioritized planner is deterministic and fast but not
  globally optimal; a joint or iterative repair planner could reduce the
  makespan further on hard maps.
- GUI tests cover map discovery, label matching and reload state, but not a
  real Tk event loop; widget interactions such as combobox selection still
  deserve headless or integration coverage.
- More property-based tests could explore generated maps and capacity
  combinations instead of only hand-written fixtures.
- Earlier integration of the map selector would have avoided a late feature
  branch.
- Documentation could include benchmark timings per map on a fixed machine.

### Tools

- **pytest** for unit, regression and edge-case tests.
- **flake8** for style, including the 79-column limit.
- **mypy --strict** for complete type hints.
- **GitHub Actions** (`.github/workflows/ci.yml`) runs on Ubuntu with Python
  3.10 and executes `scripts/ci.sh`.
- **Makefile** for a consistent local workflow.
- **`scripts/ci.sh`** also rejects the forbidden `networkx`/`graphlib` imports
  and skips checks gracefully while the repository has no Python files.
- **`scripts/check_memory.py`** repeatedly runs the full pipeline and flags
  retained domain objects.
