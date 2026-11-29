"""Sample orders for blind parts, when a test does not type its own.

Group sessions take order row ((session - 1) mod rows) + 1, so the rows should be balanced: every condition
appears in every position equally often over one cycle of rows.
"""
from collections import Counter


def williams(n):
    """Williams design for n distinct conditions: every condition once per position, and every condition
    follows every other equally often (first-order carry-over balance). n rows for even n, 2n for odd n."""
    first, lo, hi = [0], 1, n - 1
    while len(first) < n:
        first.append(lo); lo += 1
        if len(first) < n:
            first.append(hi); hi -= 1
    rows = [[(c + i) % n for c in first] for i in range(n)]
    if n % 2:
        rows += [list(reversed(r)) for r in rows]
    return rows


def spread(samples):
    """Arrange a multiset so equal conditions are not neighbours where possible (also across the wrap)."""
    left, out = Counter(samples), []
    order = list(dict.fromkeys(samples))                     # keep first-seen order for a stable result
    while left:
        cands = sorted((c for c in order if left[c]), key=lambda c: (-left[c], order.index(c)))
        pick = next((c for c in cands if not out or c != out[-1]), cands[0])
        out.append(pick)
        left[pick] -= 1
        if not left[pick]:
            del left[pick]
    return out


def balanced(samples):
    """Rows of sample orders. Distinct conditions: a Williams design. Repeated conditions (e.g. D, D, L, H):
    the n rotations of a spread-out arrangement, which puts every condition in every position exactly as
    often as it occurs in the list."""
    samples = list(samples)
    if len(set(samples)) == len(samples):
        return [[samples[i] for i in r] for r in williams(len(samples))]
    base = spread(samples)
    return [base[i:] + base[:i] for i in range(len(base))]
