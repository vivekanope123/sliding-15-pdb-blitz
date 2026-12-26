"""Exact 15-puzzle solver: bucketed A* guided by additive pattern databases.

Two disjoint 5-5-5 partitions of the fifteen tiles each carry a pattern
database (tables.txt, LZMA + base85): for every placement of a group's
five tiles, the fewest slides of those tiles that bring them home, with
the blank free to start anywhere. Summing the three groups of a
partition lower-bounds the true optimum, because every slide moves a
tile of exactly one group. Each partition is also read transposed --
the board reflected in its main diagonal, which fixes the blank's home
corner -- giving four admissible readings from six tables; the search
heuristic is their maximum.

A* buckets nodes by f = g + h and, inside a bucket, expands the
deepest node first, which collapses the many equal-f expansions a plain
queue would make. The heuristic is admissible but not consistent (the
blank-free table value can drop by more than one in a slide), so nodes
are reopened whenever a cheaper path reaches them, and the bucket
pointer steps back if a child lands below it. The first time the goal
is expanded its g is therefore the proven minimum.

State is one 64-bit integer, four bits per cell. Each node carries its
twelve pattern-table indices and values, so a child updates only the
four groups its moved tile belongs to (one per reading) with a
precomputed index delta.
"""

import base64
import lzma
import os

PARTITIONS = (
    ((1, 2, 3, 4, 5), (6, 7, 8, 9, 10), (11, 12, 13, 14, 15)),
    ((1, 2, 5, 6, 9), (3, 4, 7, 8, 12), (10, 11, 13, 14, 15)),
)
TRANSPOSE = tuple((cell % 4) * 4 + cell // 4 for cell in range(16))
IDENTITY = tuple(range(16))
GOAL = sum(((i + 1) % 16) << (4 * i) for i in range(16))

# MOVES[blank] = [(neighbour, shift, xor factor), ...]
MOVES = []
for cell in range(16):
    row, col = divmod(cell, 4)
    neighbours = []
    if row > 0:
        neighbours.append(cell - 4)
    if row < 3:
        neighbours.append(cell + 4)
    if col > 0:
        neighbours.append(cell - 1)
    if col < 3:
        neighbours.append(cell + 1)
    MOVES.append(tuple(
        (nb, 4 * nb, (1 << (4 * cell)) | (1 << (4 * nb)))
        for nb in neighbours))


def load_tables():
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "tables.txt"), "rb") as handle:
        sections = handle.read().split(b"\n\n")
    tables = []
    for section in sections:
        packed = b"".join(section.split())
        if packed:
            tables.append(lzma.decompress(base64.b85decode(packed)))
    return tables


TABLES = load_tables()

# READINGS[r] = [(table, [(tile, place), ...], cell_map), ...] for 3 groups.
READINGS = []
for pi, partition in enumerate(PARTITIONS):
    for cell_map, transposed in ((IDENTITY, False), (TRANSPOSE, True)):
        groups = []
        for gi, group in enumerate(partition):
            entries = []
            for i, tile in enumerate(group):
                if transposed:
                    tile = TRANSPOSE[tile - 1] + 1
                entries.append((tile, 16 ** i))
            groups.append((TABLES[pi * 3 + gi], tuple(entries), cell_map))
        READINGS.append(tuple(groups))
READINGS = tuple(READINGS)

# DELTAS[tile][blank * 16 + neighbour] = ((slot, reading, delta, table), ...)
# one entry per reading: how that reading's group index moves when the
# tile slides from neighbour into blank.
DELTAS = [[None] * 256 for _ in range(16)]
for tile in range(1, 16):
    updates = []
    for r, groups in enumerate(READINGS):
        for gi, (table, entries, cell_map) in enumerate(groups):
            for entry_tile, place in entries:
                if entry_tile == tile:
                    updates.append((r * 3 + gi, r, place, cell_map, table))
    for blank in range(16):
        for nb in range(16):
            DELTAS[tile][blank * 16 + nb] = tuple(
                (slot, r, (cell_map[blank] - cell_map[nb]) * place, table)
                for slot, r, place, cell_map, table in updates)

# Buckets are allocated once and cleared after each board: leftover
# frontier nodes stay in their stacks, so solve() records every stack it
# touches and empties them before returning.
BUCKETS = [[[] for _ in range(96)] for _ in range(128)]
TOP_G = [-1] * 128


def solve(board):
    pos = [0] * 16
    state = 0
    for i, value in enumerate(board):
        pos[value] = i
        state |= value << (4 * i)
    # slots[0:12] are the table indices, slots[12:24] their values; one
    # list copy per child instead of two.
    slots = [0] * 24
    sums = [0] * 4
    for r, groups in enumerate(READINGS):
        for gi, (table, entries, cell_map) in enumerate(groups):
            idx = 0
            for tile, place in entries:
                idx += cell_map[pos[tile]] * place
            slot = r * 3 + gi
            slots[slot] = idx
            slots[slot + 12] = table[idx]
            sums[r] += slots[slot + 12]

    buckets = BUCKETS
    top_g = TOP_G
    touched = []
    f = max(sums)
    buckets[f][0].append((state, pos[0], 0, slots, sums))
    touched.append((f, 0))
    top_g[f] = 0
    seen = {state: 0}
    seen_get = seen.get
    deltas = DELTAS
    moves = MOVES
    answer = None
    while answer is None:
        while f < 128 and top_g[f] < 0:
            f += 1
        while top_g[f] >= 0 and not buckets[f][top_g[f]]:
            top_g[f] -= 1
        if top_g[f] < 0:
            continue
        state, blank, g, slots, sums = buckets[f][top_g[f]].pop()
        if seen_get(state, -1) < g:
            continue
        if state == GOAL:
            answer = g
            break
        ng = g + 1
        for nb, shift, mask in moves[blank]:
            tile = (state >> shift) & 15
            child_state = state ^ (tile * mask)
            if seen_get(child_state, 999) <= ng:
                continue
            seen[child_state] = ng
            cslots = slots[:]
            csums = sums[:]
            for slot, r, delta, table in deltas[tile][blank * 16 + nb]:
                nidx = slots[slot] + delta
                cslots[slot] = nidx
                nh = table[nidx]
                csums[r] += nh - slots[slot + 12]
                cslots[slot + 12] = nh
            best = csums[0]
            if csums[1] > best:
                best = csums[1]
            if csums[2] > best:
                best = csums[2]
            if csums[3] > best:
                best = csums[3]
            cf = ng + best
            stack = buckets[cf][ng]
            if not stack:
                touched.append((cf, ng))
            stack.append((child_state, nb, ng, cslots, csums))
            if ng > top_g[cf]:
                top_g[cf] = ng
            if cf < f:
                f = cf
    for bf, bg in touched:
        buckets[bf][bg].clear()
    for i in range(128):
        top_g[i] = -1
    return answer


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = [n for n in os.listdir(input_dir) if n.endswith(".in")][0]
    with open(os.path.join(input_dir, name), "rb") as handle:
        numbers = list(map(int, handle.read().split()))
    answers = []
    for start in range(0, len(numbers), 16):
        answers.append(str(solve(numbers[start:start + 16])))
    with open(os.path.join(output_dir, name[:-3] + ".out"), "w") as handle:
        handle.write("\n".join(answers) + "\n")


if __name__ == "__main__":
    main()
