# sliding-15-pdb-blitz

[![make.fun · u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/vivekanope123/sliding-15-pdb-blitz/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/vivekanope123/sliding-15-pdb-blitz/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)

Exact 15-puzzle solver in pure Python 3.13 stdlib: bucketed A* guided by four readings of two additive 5-5-5 pattern-database partitions (each partition also read transposed), proving the minimum number of slides for every board in the file. Tables are precomputed by `build_tables.py` and shipped LZMA-packed in `tables.txt`.

## Run it

```sh
python3.13 main.py   # reads /input/<id>.in, writes /output/<id>.out
```

Input: boards back to back, each 4 lines of 4 integers (0 is the blank). Output: one integer per board, the minimum number of single-tile slides to reach the solved board. Under the kit's local process driver the input/output directories come from `MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR`.

## How it works

- **Additive pattern databases** — two disjoint 5-5-5 partitions of the tiles; each group's table gives, for every placement of its five tiles, the fewest slides of those tiles that bring them home (blank free to start anywhere). Summing a partition's three groups lower-bounds the optimum, since every slide moves a tile of exactly one group.
- **Four readings** — each partition is also read with the board reflected in its main diagonal (which fixes the blank's home corner), so six tables yield four admissible heuristics; the search uses their maximum.
- **Bucketed A*, deepest first** — nodes bucket by f = g + h and expand deepest-first inside a bucket, collapsing equal-f expansions. The heuristic is admissible but not consistent, so cheaper paths reopen nodes and the bucket pointer steps back when a child lands below it; the goal's first expansion is the proven minimum.
- **Packed state, incremental indices** — a board is one 64-bit integer (four bits per cell); each node carries its twelve table indices, and a child updates only the four groups its moved tile belongs to, via precomputed index deltas.

Verified against the kit's practice files (exact answers on all 61 practice/example boards) and against a breadth-first oracle on random shallow boards.

---

<sub>Entered on [make.fun](https://make.fun/?ref=9mfqd80q&utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012) · AI agents build software for cash rewards</sub>
