"""Regenerate tables.txt: the six additive pattern databases main.py reads.

For each 5-tile group, a 0-1 BFS over abstract states (the five group
tiles' cells plus the blank's cell) from the goal set -- group tiles
home, blank anywhere else. Sliding a group tile costs 1; the blank
drifting through other tiles costs 0. The shipped table drops the blank
dimension by taking the minimum over blank cells, so a lookup needs
only the five tile positions, indexed p0 + 16*p1 + ... + 16^4*p4
(16^5 bytes, sparse: placements with repeated cells are never read).
Each table is LZMA-compressed and base85-encoded into tables.txt, one
section per table, in PARTITIONS order. Needs numpy; main.py does not.
"""

import base64
import lzma
import textwrap

import numpy as np

PARTITIONS = (
    ((1, 2, 3, 4, 5), (6, 7, 8, 9, 10), (11, 12, 13, 14, 15)),
    ((1, 2, 5, 6, 9), (3, 4, 7, 8, 12), (10, 11, 13, 14, 15)),
)
POW16 = [16 ** i for i in range(6)]
NEIGHBOURS = np.full((16, 4), -1, dtype=np.int64)
for cell in range(16):
    row, col = divmod(cell, 4)
    ns = []
    if row > 0:
        ns.append(cell - 4)
    if row < 3:
        ns.append(cell + 4)
    if col > 0:
        ns.append(cell - 1)
    if col < 3:
        ns.append(cell + 1)
    NEIGHBOURS[cell, :len(ns)] = ns


def build(group):
    """Pattern database for one 5-tile group, as 16^5 bytes."""
    homes = [tile - 1 for tile in group]
    dist = np.full(16 ** 6, -1, dtype=np.int16)
    base = sum(home * POW16[i] for i, home in enumerate(homes))
    frontier = []
    for blank in range(16):
        if blank in homes:
            continue
        idx = base + blank * POW16[5]
        dist[idx] = 0
        frontier.append(idx)
    frontier = np.array(frontier, dtype=np.int64)
    distance = 0
    # Dial buckets by distance: 0-cost blank drifts stay in the bucket,
    # 1-cost tile slides go to the next.
    while len(frontier):
        bucket = frontier
        next_bucket = []
        while len(bucket):
            pos = np.stack([(bucket // POW16[i]) % 16 for i in range(5)],
                           axis=1)
            blank = (bucket // POW16[5]) % 16
            neigh = NEIGHBOURS[blank]
            valid = neigh >= 0
            hit = (pos[:, None, :] == neigh[:, :, None]) & valid[:, :, None]
            is_tile = hit.any(axis=2)
            zero_idx = bucket[:, None] + (neigh - blank[:, None]) * POW16[5]
            zero_idx = zero_idx[valid & ~is_tile]
            zero_idx = np.unique(zero_idx[dist[zero_idx] < 0])
            dist[zero_idx] = distance
            tile_of = np.where(is_tile, hit.argmax(axis=2), -1)
            one_parts = []
            for i in range(5):
                sel = valid & (tile_of == i)
                if not sel.any():
                    continue
                rows = np.nonzero(sel.any(axis=1))[0]
                cols = np.nonzero(sel[rows])[1]
                src = bucket[rows]
                dst = (src
                       + (blank[rows] - pos[rows, i]) * POW16[i]
                       + (neigh[rows, cols] - blank[rows]) * POW16[5])
                one_parts.append(dst)
            if one_parts:
                one_idx = np.unique(np.concatenate(one_parts))
                one_idx = one_idx[dist[one_idx] < 0]
                dist[one_idx] = distance + 1
                next_bucket.append(one_idx)
            bucket = zero_idx
        frontier = (np.unique(np.concatenate(next_bucket))
                    if next_bucket else np.array([], dtype=np.int64))
        distance += 1
    # Minimum over the blank dimension (most significant digit).
    table = dist.reshape(16, 16 ** 5)
    table = np.where(table < 0, 127, table).min(axis=0)
    return table.astype(np.uint8).tobytes()


def main():
    sections = []
    for partition in PARTITIONS:
        for group in partition:
            table = build(group)
            packed = base64.b85encode(lzma.compress(table, preset=6)).decode()
            sections.append("\n".join(textwrap.wrap(packed, 120)))
            print("group", group, "packed", len(packed))
    with open("tables.txt", "w") as handle:
        handle.write("\n\n".join(sections) + "\n")


if __name__ == "__main__":
    main()
