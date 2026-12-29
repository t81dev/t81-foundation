"""Pure-Python reference for Dual-Rail ``(P, N)`` integer accumulation.

A trit is the difference of two disjoint bits. The dot product accumulates an
integer. A 128-trit block that is all zeros on either side contributes nothing,
so skipping it gives the same sum as the dense product.

Use ``rail_dot`` to check small Dual-Rail fixtures locally. This module does not
parse SBDR1T2D, use CanonFS, or evaluate ``max_abs_err``, which remains a VM
execution gate. Do not pass its results into ``t81.tx_commit`` ``max_abs_err``.
"""

from __future__ import annotations

from typing import Sequence

Trit = int
Matrix = tuple[tuple[int, ...], ...]
Rails = tuple[tuple[int, ...], tuple[int, ...]]

PROCESS_BLOCK_TRITS = 128


def _trit(value: int) -> Trit:
    if value not in (-1, 0, 1):
        raise ValueError(f"trit must be -1, 0, or +1, got {value}")
    return value


def _bit(value: int) -> int:
    if value not in (0, 1):
        raise ValueError(f"rail bit must be 0 or 1, got {value}")
    return value


def rails_from_trit(value: Trit) -> tuple[int, int]:
    """Return the disjoint ``(positive, negative)`` bits for a trit."""
    trit = _trit(value)
    return (int(trit > 0), int(trit < 0))


def trit_from_rails(positive: int, negative: int) -> Trit:
    """Recover a trit. Overlapping rails are rejected."""
    pos = _bit(positive)
    neg = _bit(negative)
    if pos and neg:
        raise ValueError("rails must be disjoint")
    return pos - neg


def pack_rails(trits: Sequence[Trit]) -> Rails:
    """Pack a trit vector into disjoint positive and negative rails."""
    pairs = [rails_from_trit(value) for value in trits]
    return tuple(pos for pos, _ in pairs), tuple(neg for _, neg in pairs)


def unpack_rails(positive: Sequence[int], negative: Sequence[int]) -> tuple[Trit, ...]:
    """Unpack disjoint rails into trits."""
    if len(positive) != len(negative):
        raise ValueError("rail lengths differ")
    return tuple(trit_from_rails(pos, neg) for pos, neg in zip(positive, negative))


def rail_dot(left: Sequence[Trit], right: Sequence[Trit]) -> int:
    """Return the integer sum of ``left[i] * right[i]``."""
    if len(left) != len(right):
        raise ValueError("dot-product lengths differ")
    return sum(_trit(a) * _trit(b) for a, b in zip(left, right))


def rail_dot_blocked(
    left: Sequence[Trit],
    right: Sequence[Trit],
    *,
    block: int = PROCESS_BLOCK_TRITS,
) -> int:
    """Return ``rail_dot``, skipping blocks where either side is all zeros."""
    if block <= 0:
        raise ValueError("block must be positive")
    if len(left) != len(right):
        raise ValueError("dot-product lengths differ")
    total = 0
    for start in range(0, len(left), block):
        left_block = [_trit(value) for value in left[start:start + block]]
        right_block = [_trit(value) for value in right[start:start + block]]
        if not any(left_block) or not any(right_block):
            continue
        total += sum(a * b for a, b in zip(left_block, right_block))
    return total


def rail_matrix_multiply(
    left: Sequence[Sequence[Trit]], right: Sequence[Sequence[Trit]]
) -> Matrix:
    """Return the matrix product whose entries are integer rail dots."""
    if not left or not right or not left[0] or not right[0]:
        raise ValueError("matrices must be non-empty")
    if any(len(row) != len(left[0]) for row in left) or any(len(row) != len(right[0]) for row in right):
        raise ValueError("matrix rows must be rectangular")
    if len(left[0]) != len(right):
        raise ValueError("inner matrix dimensions differ")
    columns = tuple(zip(*right))
    return tuple(tuple(rail_dot(row, column) for column in columns) for row in left)


def process_product_matches(left: Sequence[Trit], right: Sequence[Trit]) -> bool:
    """Return whether both inputs round-trip through rails and the blocked sum matches."""
    for values in (left, right):
        if unpack_rails(*pack_rails(values)) != tuple(values):
            return False
    return rail_dot_blocked(left, right) == rail_dot(left, right)
