"""Tests for the pure-Python Dual-Rail reference in t81.discrete_process."""

from __future__ import annotations

import itertools
from pathlib import Path
import sys
import unittest

SDK_PYTHON = Path(__file__).resolve().parents[2] / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

from t81 import discrete_process as dp  # noqa: E402


class DiscreteProcessTest(unittest.TestCase):
    def test_rails_round_trip_and_reject_invalid_input(self) -> None:
        trits = (-1, 0, 1, 1, -1)
        positive, negative = dp.pack_rails(trits)
        self.assertEqual(positive, (0, 0, 1, 1, 0))
        self.assertEqual(negative, (1, 0, 0, 0, 1))
        self.assertEqual(dp.unpack_rails(positive, negative), trits)
        for call in (
            lambda: dp.trit_from_rails(1, 1),
            lambda: dp.trit_from_rails(2, 0),
            lambda: dp.rails_from_trit(2),
            lambda: dp.unpack_rails((1,), ()),
        ):
            with self.assertRaises(ValueError):
                call()

    def test_dot_matches_exhaustive_small_vectors(self) -> None:
        vectors = list(itertools.product((-1, 0, 1), repeat=3))
        for left in vectors:
            for right in vectors:
                expected = sum(a * b for a, b in zip(left, right))
                self.assertEqual(dp.rail_dot(left, right), expected)
                self.assertEqual(dp.rail_dot_blocked(left, right, block=2), expected)

    def test_blocked_sum_matches_dense(self) -> None:
        block = dp.PROCESS_BLOCK_TRITS
        left = (1,) * block + (0,) * block + (-1,) * 5
        right = (1,) * (block * 2 + 5)
        self.assertEqual(dp.rail_dot(left, right), block - 5)
        self.assertEqual(dp.rail_dot_blocked(left, right), block - 5)
        self.assertTrue(dp.process_product_matches(left, right))

    def test_blocked_sum_rejects_invalid_trits_in_skipped_blocks(self) -> None:
        with self.assertRaises(ValueError):
            dp.rail_dot_blocked((0, 0), (1, 2))
        with self.assertRaises(ValueError):
            dp.rail_dot_blocked((1,), (1,), block=0)
        with self.assertRaises(ValueError):
            dp.rail_dot((1,), ())

    def test_matrix_multiply(self) -> None:
        self.assertEqual(dp.rail_matrix_multiply(((1, -1), (0, 1)), ((1, -1), (1, 0))), ((0, -1), (1, 0)))
        for left, right in (((), ((1,),)), (((1, 0), (1,)), ((1,), (1,))), (((1,),), ((1,), (1,)))):
            with self.assertRaises(ValueError):
                dp.rail_matrix_multiply(left, right)


if __name__ == "__main__":
    unittest.main()
