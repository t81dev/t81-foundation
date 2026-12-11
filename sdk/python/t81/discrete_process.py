"""Pure reference for the Dual-Rail process step.

A trit is the difference of two disjoint bits. The layer step accumulates an
integer. A 128-trit block that is all zeros on either side contributes nothing,
and skipping it is required to match the dense sum.

This module does not parse SBDR1T2D, talk to CanonFS, or evaluate
``max_abs_err``. Those remain the VM's execution gates. Int8-activation
Dual-Rail unpack is a recorded negative (``cpu_dualrail_unpack``) and is not
represented here.

Oracle role for agents: use ``rail_dot`` / ``process_product_matches`` to check
small Dual-Rail fixtures locally. Do not pass Python results into
``t81.tx_commit`` ``max_abs_err``. Native MCP tools that touch rails
(``t81.diff_check``, ``t81.memory_search``, ``t81.adapter_apply``) remain the
control-plane authority under ``--root``.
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
    """Return ``(positive, negative)`` with ``positive AND negative == 0``."""
    trit = _trit(value)
    if trit > 0:
        return (1, 0)
    if trit < 0:
        return (0, 1)
    return (0, 0)


def trit_from_rails(positive: int, negative: int) -> Trit:
    """Recover a trit. Overlapping rails are rejected."""
    pos = _bit(positive)
    neg = _bit(negative)
    if pos and neg:
        raise ValueError("rails must be disjoint")
    return pos - neg


def pack_rails(trits: Sequence[Trit]) -> Rails:
    """Pack a trit vector into disjoint positive and negative rails."""
    positive = []
    negative = []
    for value in trits:
        pos, neg = rails_from_trit(value)
        positive.append(pos)
        negative.append(neg)
    return tuple(positive), tuple(negative)


def unpack_rails(positive: Sequence[int], negative: Sequence[int]) -> tuple[Trit, ...]:
    """Unpack disjoint rails into trits."""
    if len(positive) != len(negative):
        raise ValueError("rail lengths differ")
    return tuple(trit_from_rails(pos, neg) for pos, neg in zip(positive, negative))


def rail_dot(left: Sequence[Trit], right: Sequence[Trit]) -> int:
    """Integer accumulator ``sum t_i u_i``. The result is not a trit."""
    if len(left) != len(right):
        raise ValueError("dot-product lengths differ")
    total = 0
    for left_trit, right_trit in zip(left, right):
        total += _trit(left_trit) * _trit(right_trit)
    return total


def rail_dot_blocked(
    left: Sequence[Trit],
    right: Sequence[Trit],
    *,
    block: int = PROCESS_BLOCK_TRITS,
) -> int:
    """Dense integer dot, skipping a block when either side is all zeros.

    The default block is the 128-trit SBDR block. Skipping is valid only because
    a zero block contributes 0, so the result equals ``rail_dot``.
    """
    if block <= 0:
        raise ValueError("block must be positive")
    if len(left) != len(right):
        raise ValueError("dot-product lengths differ")
    total = 0
    for start in range(0, len(left), block):
        end = start + block
        left_block = left[start:end]
        right_block = right[start:end]
        if all(trit == 0 for trit in left_block) or all(trit == 0 for trit in right_block):
            continue
        total += rail_dot(left_block, right_block)
    return total


def rail_matrix_multiply(
    left: Sequence[Sequence[Trit]], right: Sequence[Sequence[Trit]]
) -> Matrix:
    """Matrix product whose entries are integer rail dots, not lattice joins."""
    if not left or not right or not left[0] or not right[0]:
        raise ValueError("matrices must be non-empty")
    if any(len(row) != len(left[0]) for row in left) or any(len(row) != len(right[0]) for row in right):
        raise ValueError("matrix rows must be rectangular")
    if len(left[0]) != len(right):
        raise ValueError("inner matrix dimensions differ")
    columns = tuple(tuple(row[col] for row in right) for col in range(len(right[0])))
    return tuple(tuple(rail_dot(row, column) for column in columns) for row in left)


def process_product_matches(left: Sequence[Trit], right: Sequence[Trit]) -> bool:
    """True when the blocked 128-trit sum equals the dense trit sum and the rails round-trip."""
    positive, negative = pack_rails(left)
    if unpack_rails(positive, negative) != tuple(_trit(value) for value in left):
        return False
    other_pos, other_neg = pack_rails(right)
    if any(pos and neg for pos, neg in zip(positive, negative)) or any(
        pos and neg for pos, neg in zip(other_pos, other_neg)
    ):
        return False
    return rail_dot_blocked(left, right) == rail_dot(left, right)
