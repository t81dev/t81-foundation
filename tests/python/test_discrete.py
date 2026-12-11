"""Original checks for t81.discrete. Examples are T81's, not a textbook's."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

from t81.discrete import (  # noqa: E402
    Graph,
    induction_holds,
    recursive_sequence,
    arithmetic_series,
    combinations,
    equivalence_classes,
    exists,
    factorial_count,
    forces_shared_hole,
    forall,
    from_balanced,
    gcd,
    is_bijective,
    is_equivalence,
    is_injective,
    lcm,
    logically_equivalent,
    matrix_add,
    matrix_multiply,
    modular_inverse,
    permutations,
    pigeonhole_minimum,
    power_set,
    relation,
    set_complement,
    set_intersection,
    set_union,
    t_and,
    t_iff,
    t_implies,
    t_not,
    t_or,
    t_xor,
    to_balanced,
    transitive_closure,
    trit_matrix_multiply,
    truth_table,
)


class DiscreteMathTests(unittest.TestCase):
    def test_lattice_identities(self) -> None:
        self.assertTrue(
            logically_equivalent(lambda a: t_not(t_not(a)), lambda a: a, 1)
        )
        self.assertTrue(
            logically_equivalent(
                lambda a, b: t_not(t_and(a, b)),
                lambda a, b: t_or(t_not(a), t_not(b)),
                2,
            )
        )
        self.assertEqual(t_implies(-1, 1), 1)
        self.assertEqual(t_implies(1, -1), -1)
        self.assertEqual(t_iff(1, 1), 1)
        self.assertEqual(t_iff(1, -1), -1)
        self.assertEqual(t_iff(0, 0), 0)
        self.assertEqual(t_xor(1, -1), -1)
        self.assertEqual(len(truth_table(2)), 9)

    def test_finite_quantifiers(self) -> None:
        self.assertEqual(forall([1, 1, 1]), 1)
        self.assertEqual(forall([1, 0, 1]), 0)
        self.assertEqual(forall([1, -1]), -1)
        self.assertEqual(exists([-1, 0, -1]), 0)
        self.assertEqual(exists([-1, 1]), 1)
        self.assertEqual(forall([]), 1)
        self.assertEqual(exists([]), -1)

    def test_sets_and_functions(self) -> None:
        self.assertEqual(set_union([1, 2], [2, 3]), frozenset({1, 2, 3}))
        self.assertEqual(set_intersection([1, 2], [2, 3]), frozenset({2}))
        self.assertEqual(set_complement([0, 1, -1], [0]), frozenset({1, -1}))
        self.assertEqual(len(power_set(["a", "b"])), 4)
        domain = (0, 1, 2)
        self.assertTrue(is_injective(domain, lambda n: n + 1))
        self.assertFalse(is_injective(domain, lambda n: n // 2))
        self.assertTrue(is_bijective(domain, {1, 2, 3}, lambda n: n + 1))

    def test_balanced_numerals_and_series(self) -> None:
        for value in range(-40, 41):
            self.assertEqual(from_balanced(to_balanced(value)), value)
        self.assertEqual(to_balanced(3), (0, 1))
        self.assertEqual(arithmetic_series(1, 4, 2), 16)
        self.assertEqual(gcd(54, 24), 6)
        self.assertEqual(lcm(4, 6), 12)
        self.assertEqual(modular_inverse(3, 10), 7)

    def test_counting(self) -> None:
        self.assertEqual(factorial_count(5), 120)
        self.assertEqual(permutations(5, 2), 20)
        self.assertEqual(combinations(5, 2), 10)
        self.assertEqual(pigeonhole_minimum(5, 2), 3)
        self.assertTrue(forces_shared_hole(3, 2))
        self.assertFalse(forces_shared_hole(2, 2))

    def test_matrices(self) -> None:
        self.assertEqual(matrix_add([[1, 0], [-1, 1]], [[0, 1], [1, -1]]), ((1, 1), (0, 0)))
        self.assertEqual(matrix_multiply([[1, 2], [0, 1]], [[3], [4]]), ((11,), (4,)))
        self.assertEqual(
            trit_matrix_multiply([[1, -1], [0, 1]], [[1, 0], [-1, 1]]),
            ((1, 0), (0, 1)),
        )

    def test_relations_and_graphs(self) -> None:
        pairs = relation([("a", "b"), ("b", "c")])
        closed = transitive_closure(pairs)
        self.assertIn(("a", "c"), closed)
        domain = ("a", "b")
        equiv = relation([("a", "a"), ("b", "b"), ("a", "b"), ("b", "a")])
        self.assertTrue(is_equivalence(domain, equiv))
        self.assertEqual(equivalence_classes(domain, equiv), frozenset({frozenset({"a", "b"})}))
        tree = Graph(("a", "b", "c"), (("a", "b"), ("b", "c")))
        self.assertTrue(tree.is_tree())
        self.assertTrue(tree.path_exists("a", "c"))
        self.assertEqual(tree.degree("b"), 2)
        cycle = Graph(("a", "b", "c"), (("a", "b"), ("b", "c"), ("c", "a")))
        self.assertFalse(cycle.is_tree())
        self.assertEqual(len(cycle.connected_components()), 1)
        path = Graph(("a", "b", "c"), (("a", "b"), ("b", "c")))
        self.assertTrue(path.is_bipartite())
        self.assertFalse(cycle.is_bipartite())
        dag = Graph(("a", "b", "c"), (("a", "c"), ("a", "b"), ("b", "c")), directed=True)
        self.assertEqual(dag.topological_order(), ("a", "b", "c"))

    def test_finite_induction_and_recursion(self) -> None:
        self.assertTrue(induction_holds(lambda n: n * (n + 1) % 2 == 0, 12))
        self.assertFalse(induction_holds(lambda n: n < 3, 5))
        self.assertEqual(
            recursive_sequence(1, 4, lambda _n, prev: prev * 3),
            (1, 3, 9, 27, 81),
        )


if __name__ == "__main__":
    unittest.main()
