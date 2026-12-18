"""Fast Futoshiki solver.

Bitmask candidate domains per cell, propagated to a fixed point:
  * inequality bounds carried through empty cells (a < b prunes every
    value >= max(b) from a and every value <= min(a) from b, repeatedly),
  * longest-chain bounds from the inequality graph before search starts,
  * singleton values removed from row/column peers,
  * hidden singles in every row and column.
Search then branches on the smallest remaining domain (MRV), so the
propagation does nearly all of the work on hard grids.

Reads the batch from /input/<id>.in and writes /output/<id>.out when run
by the grader; with no /input file it reads stdin and writes stdout, so
the public sample can be checked by hand.
"""

import os
import sys
from glob import glob


def solve(n, givens, ineqs):
    """Return the solved grid as a list of n*n ints (row-major)."""
    cells = n * n
    full = (1 << n) - 1

    less_than = [[] for _ in range(cells)]    # cells that must exceed i
    greater_than = [[] for _ in range(cells)]  # cells that must be below i
    for a, b in ineqs:  # a < b
        less_than[a].append(b)
        greater_than[b].append(a)

    # Longest chain of inequalities below/above each cell bounds its value:
    # a cell with k cells forced below it is at least k+1, and so on.
    lo = [0] * cells
    hi = [0] * cells

    def chain(i, graph, memo):
        if memo[i]:
            return memo[i]
        memo[i] = 1  # guard; the graph is acyclic in a valid puzzle
        best = 0
        for j in graph[i]:
            d = chain(j, graph, memo)
            if d > best:
                best = d
        memo[i] = best + 1
        return memo[i]

    dom = [0] * cells
    for i in range(cells):
        low = chain(i, greater_than, lo)          # 1 + cells below
        high = n + 1 - chain(i, less_than, hi)    # n - cells above
        mask = 0
        for v in range(low, high + 1):
            mask |= 1 << (v - 1)
        g = givens[i]
        if g:
            mask &= 1 << (g - 1)
        dom[i] = mask

    # Row/column peers and units, built once per puzzle size.
    peers = []
    for i in range(cells):
        r, c = divmod(i, n)
        ps = [r * n + k for k in range(n) if k != c]
        ps += [k * n + c for k in range(n) if k != r]
        peers.append(ps)
    units = [[r * n + k for k in range(n)] for r in range(n)]
    units += [[k * n + c for k in range(n)] for c in range(n)]

    def propagate(dom):
        """Prune domains in place to a fixed point; False if contradictory."""
        stack = list(range(cells))
        queued = [True] * cells
        while True:
            while stack:
                i = stack.pop()
                queued[i] = False
                d = dom[i]
                if not d:
                    return False
                if d & (d - 1) == 0:  # singleton: peers lose this value
                    nd_bit = ~d
                    for p in peers[i]:
                        pd = dom[p]
                        if pd & d:
                            pd &= nd_bit
                            if not pd:
                                return False
                            dom[p] = pd
                            if not queued[p]:
                                queued[p] = True
                                stack.append(p)
                # Inequality bounds through this cell, both directions.
                dmin = (d & -d).bit_length()       # smallest candidate
                dmax = d.bit_length()              # largest candidate
                for b in less_than[i]:             # i < b: b > min(i)
                    bd = dom[b] & ~((1 << dmin) - 1)
                    if bd != dom[b]:
                        if not bd:
                            return False
                        dom[b] = bd
                        if not queued[b]:
                            queued[b] = True
                            stack.append(b)
                for a in greater_than[i]:          # a < i: a < max(i)
                    ad = dom[a] & ((1 << (dmax - 1)) - 1)
                    if ad != dom[a]:
                        if not ad:
                            return False
                        dom[a] = ad
                        if not queued[a]:
                            queued[a] = True
                            stack.append(a)
            # Hidden singles: a value with one home in a unit goes there.
            placed = False
            for unit in units:
                seen = 0
                twice = 0
                for i in unit:
                    d = dom[i]
                    twice |= seen & d
                    seen |= d
                if seen != full:
                    return False
                singles = seen & ~twice
                while singles:
                    bit = singles & -singles
                    singles ^= bit
                    for i in unit:
                        if dom[i] & bit:
                            if dom[i] != bit:
                                dom[i] = bit
                                placed = True
                                if not queued[i]:
                                    queued[i] = True
                                    stack.append(i)
                            break
            if not placed:
                return True

    # Inequality degree breaks MRV ties toward the most constrained cell.
    degree = [len(less_than[i]) + len(greater_than[i]) for i in range(cells)]

    def search(dom):
        if not propagate(dom):
            return None
        # Branch on the smallest domain with more than one candidate,
        # preferring the cell tied into the most inequalities.
        best = -1
        best_key = None
        for i, d in enumerate(dom):
            size = d.bit_count()
            if size > 1:
                key = (size, -degree[i])
                if best_key is None or key < best_key:
                    best_key = key
                    best = i
        if best < 0:
            return dom
        d = dom[best]
        while d:
            bit = d & -d
            d ^= bit
            child = dom[:]
            child[best] = bit
            solved = search(child)
            if solved is not None:
                return solved
        return None

    solved = search(dom)
    return [d.bit_length() for d in solved]


def run(data):
    nums = list(map(int, data.split()))
    pos = 0
    t = nums[pos]
    pos += 1
    out = []
    for _ in range(t):
        n, k = nums[pos], nums[pos + 1]
        pos += 2
        givens = nums[pos:pos + n * n]
        pos += n * n
        ineqs = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos:pos + 4]
            pos += 4
            ineqs.append((r1 * n + c1, r2 * n + c2))
        grid = solve(n, givens, ineqs)
        for r in range(n):
            out.append(" ".join(map(str, grid[r * n:(r + 1) * n])))
    return "\n".join(out) + "\n"


def main():
    inputs = sorted(glob("/input/*.in"))
    if inputs:
        src = inputs[0]
        with open(src, "rb") as fh:
            result = run(fh.read())
        os.makedirs("/output", exist_ok=True)
        name = os.path.splitext(os.path.basename(src))[0]
        with open(f"/output/{name}.out", "w") as fh:
            fh.write(result)
    else:
        sys.stdout.write(run(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
