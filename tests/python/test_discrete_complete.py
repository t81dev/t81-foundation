"""Behavioral checks for the finite operations behind every discrete-math section."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SDK_PYTHON = REPO_ROOT / "sdk" / "python"
if str(SDK_PYTHON) not in sys.path:
    sys.path.insert(0, str(SDK_PYTHON))

import t81.discrete as discrete  # noqa: E402
from t81.discrete import (  # noqa: E402
    FiniteAutomaton,
    Graph,
    MealyMachine,
    MooreMachine,
    RootedTree,
    argument_valid,
    articulation_points,
    bayes,
    binomial_symmetry_holds,
    bool_and,
    bridges,
    chromatic_number,
    chinese_remainder,
    combinations_of,
    combinations_with_repetition,
    complete_graph,
    contradictory,
    covers,
    cycle_graph,
    cyk_accepts,
    dijkstra,
    dnf_covers,
    euler_circuit,
    euler_trail,
    eval_expression,
    eval_gates,
    events_independent,
    expected_value,
    factorize,
    geometric_series,
    graph_is_planar,
    graphs_isomorphic,
    greedy_coloring,
    grows_at_least_as_fast,
    hamilton_path,
    inclusion_exclusion,
    insertion_sort,
    integer_digits,
    is_complete,
    is_partial_order,
    is_prime,
    is_regular,
    is_strongly_connected,
    kruskal,
    linear_congruential,
    linear_recurrence,
    matrix_power,
    maximal_elements,
    mergesort,
    minimal_elements,
    minimize_dnf,
    minterms,
    modus_ponens,
    multiset_permutations,
    pascal_identity_holds,
    path_graph,
    permutations,
    polynomial_multiply,
    prim,
    product_rule,
    quantify,
    recognizes,
    relation_matrix,
    resolve,
    rsa_decrypt,
    rsa_encrypt,
    rsa_private_exponent,
    run_turing,
    satisfiable,
    solve_linear_congruence,
    spanning_tree,
    strong_induction_holds,
    surjection_count,
    t_not,
    uniform_probability,
    variance,
    weighted_check_digit,
)


class DiscreteCompleteTest(unittest.TestCase):
    def test_every_section_names_a_callable(self) -> None:
        self.assertEqual(len(discrete.SECTION_COVERAGE), 72)
        for section, name in discrete.SECTION_COVERAGE.items():
            self.assertTrue(callable(getattr(discrete, name)), section)

    def test_logic_validity_quantifiers_and_resolution(self) -> None:
        self.assertTrue(satisfiable(lambda value: value, 1))
        self.assertTrue(argument_valid((lambda value: value,), lambda value: value, 1))
        self.assertFalse(argument_valid((lambda value: value,), t_not, 1))
        self.assertTrue(contradictory((lambda value: value, t_not), 1))
        domain = (-1, 0, 1)
        self.assertEqual(
            quantify(domain, (("forall", "x"), ("exists", "y")), lambda env: 1 if env["x"] == env["y"] else -1),
            1,
        )
        self.assertEqual(
            quantify(domain, (("forall", "x"), ("forall", "y")), lambda env: 1 if env["x"] == env["y"] else -1),
            -1,
        )
        self.assertTrue(modus_ponens(1, 1, 1))
        self.assertFalse(modus_ponens(1, 1, -1))
        self.assertEqual(resolve({"p", "q"}, {"~p", "r"}), frozenset({"q", "r"}))

    def test_sets_series_matrices_sort_and_induction(self) -> None:
        self.assertEqual(geometric_series(1, 2, 4), 15)
        self.assertEqual(matrix_power(((0, -1), (1, 0)), 2), ((-1, 0), (0, -1)))
        self.assertEqual(insertion_sort((3, 1, 2))[0], (1, 2, 3))
        self.assertEqual(mergesort((3, 1, 2))[0], (1, 2, 3))
        self.assertTrue(grows_at_least_as_fast("quadratic", "linear"))
        self.assertFalse(grows_at_least_as_fast("logarithmic", "linear"))
        self.assertTrue(strong_induction_holds(lambda n: n >= 0, 5))
        self.assertFalse(strong_induction_holds(lambda n: n != 2, 3))

    def test_number_theory_and_modular_arithmetic(self) -> None:
        self.assertTrue(is_prime(2))
        self.assertFalse(is_prime(9))
        self.assertEqual(discrete.primes_up_to(10), (2, 3, 5, 7))
        self.assertEqual(discrete.euler_phi(10), 4)
        self.assertEqual(factorize(84), ((2, 2), (3, 1), (7, 1)))
        self.assertEqual(integer_digits(13, 2), (1, 1, 0, 1))
        self.assertEqual(solve_linear_congruence(2, 4, 6), (2, 5))
        self.assertEqual(chinese_remainder(((2, 3), (3, 5), (2, 7))), 23)
        self.assertEqual(linear_congruential(0, 3, 1, 8, 3), (1, 4, 5))
        self.assertEqual(weighted_check_digit((4,), (1, 1), 10), 6)
        private, modulus = rsa_private_exponent(5, 11, 3)
        for message in range(modulus):
            self.assertEqual(rsa_decrypt(rsa_encrypt(message, 3, modulus), private, modulus), message)

    def test_counting_probability_and_recurrences(self) -> None:
        self.assertEqual(product_rule((2, 3, 4)), 24)
        self.assertEqual(permutations(5, 2), 20)
        self.assertEqual(len(combinations_of((1, 2, 3), 2)), 3)
        self.assertEqual(combinations_with_repetition(3, 2), 6)
        self.assertEqual(multiset_permutations((2, 1)), 3)
        self.assertTrue(pascal_identity_holds(5, 2))
        self.assertTrue(binomial_symmetry_holds(5, 2))
        labels = ("A", "B")
        self.assertEqual(inclusion_exclusion({frozenset({"A"}): 3, frozenset({"B"}): 3, frozenset(labels): 1}, labels), 5)
        self.assertEqual(surjection_count(3, 2), 6)
        self.assertEqual(uniform_probability(2, 4), (1, 2))
        self.assertTrue(events_independent(1, 2, 2, 4))
        self.assertEqual(bayes((1, 5), (1, 2), (1, 4)), (2, 5))
        self.assertEqual(expected_value(((0, 1), (2, 1))), (1, 1))
        self.assertEqual(variance(((0, 1), (1, 1))), (1, 4))
        self.assertEqual(linear_recurrence((1, 1), (0, 1), 6), (0, 1, 1, 2, 3, 5))
        self.assertEqual(polynomial_multiply((1, 1), (1, 1)), (1, 2, 1))

    def test_orders(self) -> None:
        domain = (1, 2, 3, 6)
        pairs = [(left, right) for left in domain for right in domain if right % left == 0]
        self.assertTrue(is_partial_order(domain, pairs))
        self.assertEqual(minimal_elements(domain, pairs), frozenset({1}))
        self.assertEqual(maximal_elements(domain, pairs), frozenset({6}))
        self.assertEqual(covers(domain, pairs), frozenset({(1, 2), (1, 3), (2, 6), (3, 6)}))
        self.assertEqual(relation_matrix((1, 2), ((1, 2),)), ((0, 1), (0, 0)))

    def test_graphs(self) -> None:
        cycle = cycle_graph(4)
        self.assertTrue(is_regular(cycle))
        self.assertFalse(is_complete(cycle))
        self.assertTrue(is_complete(complete_graph(4)))
        circuit = euler_circuit(cycle)
        self.assertIsNotNone(circuit)
        assert circuit is not None
        self.assertEqual(circuit[0], circuit[-1])
        self.assertEqual(len(circuit), 5)
        trail = euler_trail(path_graph(3))
        self.assertIsNotNone(trail)
        self.assertEqual(len(hamilton_path(cycle_graph(5)) or ()), 5)
        self.assertEqual(chromatic_number(cycle_graph(5)), 3)
        self.assertEqual(chromatic_number(cycle_graph(4)), 2)
        colors = greedy_coloring(path_graph(4))
        for src, dst in path_graph(4).edges:
            self.assertNotEqual(colors[src], colors[dst])
        renamed = Graph(("a", "b", "c", "d"), (("a", "b"), ("b", "c"), ("c", "d"), ("d", "a")))
        self.assertTrue(graphs_isomorphic(cycle, renamed))
        self.assertFalse(graphs_isomorphic(cycle, complete_graph(4)))
        bowtie = Graph((0, 1, 2, 3, 4), ((0, 1), (1, 2), (2, 0), (0, 3), (3, 4), (4, 0)))
        self.assertEqual(articulation_points(bowtie), frozenset({0}))
        self.assertEqual(bridges(path_graph(3)), frozenset({frozenset((0, 1)), frozenset((1, 2))}))
        self.assertEqual(dijkstra((0, 1, 2), ((0, 1, 1), (1, 2, 1), (0, 2, 5)), 0)[2], 2)
        tree = kruskal((0, 1, 2, 3), ((0, 1, 1), (1, 2, 4), (2, 3, 1), (3, 0, 4), (0, 2, 3)))
        self.assertEqual(sum(weight for _a, _b, weight in tree), 5)
        self.assertEqual(sum(weight for _a, _b, weight in prim((0, 1, 2, 3), ((0, 1, 1), (1, 2, 4), (2, 3, 1), (3, 0, 4), (0, 2, 3)), 0)), 5)
        directed = Graph((0, 1), ((0, 1), (1, 0)), directed=True)
        self.assertTrue(is_strongly_connected(directed))
        self.assertFalse(is_strongly_connected(Graph((0, 1), ((0, 1),), directed=True)))

    def test_planarity(self) -> None:
        self.assertTrue(graph_is_planar(path_graph(5)))
        self.assertTrue(graph_is_planar(cycle_graph(6)))
        self.assertTrue(graph_is_planar(complete_graph(4)))
        self.assertFalse(graph_is_planar(complete_graph(5)))
        utility = Graph(
            (0, 1, 2, 3, 4, 5),
            ((0, 3), (0, 4), (0, 5), (1, 3), (1, 4), (1, 5), (2, 3), (2, 4), (2, 5)),
        )
        self.assertFalse(graph_is_planar(utility))
        subdivided = Graph(
            (0, 1, 2, 3, 4, 5, 6),
            ((0, 6), (6, 3), (0, 4), (0, 5), (1, 3), (1, 4), (1, 5), (2, 3), (2, 4), (2, 5)),
        )
        self.assertFalse(graph_is_planar(subdivided))
        square_diagonal = Graph((0, 1, 2, 3), ((0, 1), (1, 2), (2, 3), (3, 0), (0, 2)))
        self.assertTrue(graph_is_planar(square_diagonal))
        k5_minus = Graph(
            range(5),
            ((a, b) for a in range(5) for b in range(a + 1, 5) if not (a == 0 and b == 1)),
        )
        self.assertTrue(graph_is_planar(k5_minus))

    def test_trees(self) -> None:
        tree = RootedTree({1: (2, 3), 2: (4,), 3: (), 4: ()}, 1)
        self.assertEqual(tree.preorder(), (1, 2, 4, 3))
        self.assertEqual(tree.postorder(), (4, 2, 3, 1))
        self.assertEqual(tree.level_order(), (1, 2, 3, 4))
        self.assertEqual(tree.inorder(), (4, 2, 1, 3))
        self.assertEqual(eval_expression(("*", ("const", 3), ("+", ("const", 4), ("const", 5)))), 27)
        spanning = spanning_tree(cycle_graph(4), 0)
        self.assertEqual(len(spanning.preorder()), 4)

    def test_boolean_minimization_matches_every_three_variable_function(self) -> None:
        self.assertEqual(minterms(lambda a, b: bool_and(a, b), 2), (3,))
        for selector in range(1 << 8):
            onset = [index for index in range(8) if (selector >> index) & 1]
            cover = minimize_dnf(onset, 3)
            for index in range(8):
                bits = tuple((index >> shift) & 1 for shift in range(2, -1, -1))
                self.assertEqual(dnf_covers(cover, bits), index in onset)
        self.assertEqual(eval_gates({"a": 1, "b": 0}, (("n", "not", ("a",)), ("c", "and", ("a", "b"))))["c"], 0)

    def test_automata_grammar_and_turing_machine(self) -> None:
        self.assertTrue(cyk_accepts((("S", "A", "B"),), (("A", "a"), ("B", "b")), "S", "ab"))
        self.assertFalse(cyk_accepts((("S", "A", "B"),), (("A", "a"), ("B", "b")), "S", "ba"))
        even = FiniteAutomaton(
            ("e", "o"),
            ("0", "1"),
            {("e", "0"): ("e",), ("e", "1"): ("o",), ("o", "0"): ("o",), ("o", "1"): ("e",)},
            "e",
            ("e",),
        )
        self.assertTrue(recognizes(even, "11"))
        self.assertFalse(recognizes(even, "1"))
        moore = MooreMachine(
            ("A", "B"),
            ("1",),
            {("A", "1"): "B", ("B", "1"): "B"},
            "A",
            {"A": 0, "B": 1},
        )
        self.assertEqual(moore.transduce("1"), (1,))
        mealy = MealyMachine(("A", "B"), ("1",), {("A", "1"): ("B", "x")}, "A")
        self.assertEqual(mealy.transduce("1"), ("x",))
        nfa = FiniteAutomaton(
            ("q0", "q1"),
            ("0", "1"),
            {("q0", "0"): ("q0",), ("q0", "1"): ("q0", "q1")},
            "q0",
            ("q1",),
        )
        determined = nfa.determinize()
        self.assertTrue(determined.accepts("1"))
        self.assertFalse(determined.accepts("0"))
        self.assertTrue(determined.accepts("01"))
        status, tape, _steps, _head, _state = run_turing(
            {("q", "1"): ("0", 1, "q"), ("q", "_"): ("_", 0, "h")},
            "q",
            ("h",),
            ("1", "1"),
        )
        self.assertEqual(status, "halt")
        self.assertEqual(tape, ("0", "0", "_"))


class DiscreteFinishTest(unittest.TestCase):
    def test_closed_forms_series_and_counting(self) -> None:
        self.assertEqual(discrete.recurrence_closed_form((3, -2), (1, 3), 4), 31)
        self.assertEqual(discrete.recurrence_closed_form((2, -1), (1, 3), 4), 9)
        self.assertEqual(
            [discrete.recurrence_closed_form((1, 1), (0, 1), index) for index in range(7)],
            [0, 1, 1, 2, 3, 5, 8],
        )
        self.assertEqual(discrete.rational_series((0, 1), (1, -1, -1), 7), (0, 1, 1, 2, 3, 5, 8))
        self.assertEqual(discrete.derangement_count(4), 9)
        self.assertEqual(discrete.stirling_second(4, 2), 7)
        self.assertEqual(discrete.master_theorem(2, 2, 1), ("case2", 1, 1))
        witness = discrete.big_o_witness(lambda n: n * n, lambda n: n * n, 1, 12)
        self.assertEqual(witness, (1, 1))

    def test_proofs_ciphers_orders_and_loops(self) -> None:
        self.assertTrue(
            discrete.proof_by_cases(
                (lambda value: 1 if value == 1 else -1, lambda value: 1 if value != 1 else -1),
                lambda _value: 1,
                1,
            )
        )
        self.assertTrue(discrete.resolution_refutation(({"p"}, {"~p"})))
        self.assertFalse(discrete.resolution_refutation(({"p", "q"},)))
        for symbol in range(26):
            cipher = discrete.affine_encrypt(symbol, 3, 4, 26)
            self.assertEqual(discrete.affine_decrypt(cipher, 3, 4, 26), symbol)
        self.assertTrue(
            discrete.while_invariant(0, lambda n: n < 4, lambda n: n + 1, lambda n: 0 <= n <= 4)
        )
        self.assertFalse(discrete.while_invariant(0, lambda n: n < 4, lambda n: n + 1, lambda n: n < 2))
        domain = (1, 2, 3, 6)
        pairs = [(left, right) for left in domain for right in domain if right % left == 0]
        self.assertTrue(discrete.is_lattice(domain, pairs))
        self.assertEqual(discrete.meet(domain, pairs, 2, 3), 1)
        self.assertEqual(discrete.join(domain, pairs, 2, 3), 6)
        joined = discrete.equijoin(((1, "a"),), 0, ((1, "b"),), 0)
        self.assertEqual(joined, frozenset({(1, "a", 1, "b")}))

    def test_paths_euler_and_trees(self) -> None:
        distances = discrete.floyd_warshall((0, 1, 2), ((0, 1, 1), (1, 2, 1), (0, 2, 5)))
        self.assertEqual(distances[(0, 2)], 2)
        self.assertEqual(discrete.bellman_ford((0, 1, 2), ((0, 1, -2), (1, 2, 3)), 0)[2], 1)
        with self.assertRaises(ValueError):
            discrete.bellman_ford((0, 1), ((0, 1, 1), (1, 0, -2)), 0)
        self.assertEqual(discrete.euler_characteristic(cycle_graph(4)), 2)
        self.assertEqual(discrete.euler_characteristic(complete_graph(4)), 2)
        bowtie = Graph((0, 1, 2, 3, 4), ((0, 1), (1, 2), (2, 0), (0, 3), (3, 4), (4, 0)))
        self.assertEqual(discrete.euler_characteristic(bowtie), 2)
        with self.assertRaises(ValueError):
            discrete.euler_characteristic(complete_graph(5))
        codes = discrete.huffman_code((("a", 1), ("b", 1), ("c", 2)))
        self.assertEqual(set(codes), {"a", "b", "c"})
        encoded = list(codes.values())
        for left in encoded:
            for right in encoded:
                if left != right:
                    self.assertFalse(right.startswith(left) or left.startswith(right))
        tree = discrete.BinarySearchTree()
        for key in (2, 1, 3):
            tree.insert(key)
        self.assertEqual(tree.inorder(), (1, 2, 3))
        self.assertTrue(tree.search(3))
        self.assertFalse(tree.search(4))
        shape = discrete.RootedTree({1: (2,), 2: ()}, 1)
        self.assertTrue(discrete.structural_induction_holds(shape, lambda node: node > 0))
        self.assertFalse(discrete.structural_induction_holds(shape, lambda node: node > 1))

    def test_grammars_and_automata(self) -> None:
        binary, terminal, start = discrete.to_chomsky_normal_form(
            (("S", ("a", "S", "b")), ("S", ("a", "b"))),
            "S",
            ("a", "b"),
        )
        self.assertTrue(discrete.cyk_accepts(binary, terminal, start, "aabb"))
        self.assertFalse(discrete.cyk_accepts(binary, terminal, start, "abba"))
        pattern = discrete.regex_to_automaton(
            ("concat", ("star", ("union", ("symbol", "a"), ("symbol", "b"))), ("symbol", "a"))
        )
        self.assertTrue(pattern.accepts("a"))
        self.assertTrue(pattern.accepts("bba"))
        self.assertFalse(pattern.accepts("b"))
        self.assertFalse(pattern.accepts(""))
        even = FiniteAutomaton(
            ("e", "o"),
            ("0", "1"),
            {("e", "0"): ("e",), ("e", "1"): ("o",), ("o", "0"): ("o",), ("o", "1"): ("e",)},
            "e",
            ("e",),
        )
        self.assertTrue(discrete.automata_equivalent(even, even))
        self.assertEqual(discrete.pumping_length(even), 2)


class ProcessLinearAlgebraTest(unittest.TestCase):
    def test_rails_round_trip_and_reject_overlap(self) -> None:
        trits = (-1, 0, 1, 1, -1)
        positive, negative = discrete.pack_rails(trits)
        self.assertEqual(discrete.unpack_rails(positive, negative), trits)
        self.assertTrue(all(pos & neg == 0 for pos, neg in zip(positive, negative)))
        with self.assertRaises(ValueError):
            discrete.trit_from_rails(1, 1)

    def test_blocked_sum_matches_dense_and_differs_from_the_lattice_product(self) -> None:
        block = discrete.PROCESS_BLOCK_TRITS
        left = (1,) * block + (0,) * block
        right = (1,) * (block * 2)
        self.assertEqual(discrete.rail_dot(left, right), block)
        self.assertEqual(discrete.rail_dot_blocked(left, right), block)
        self.assertTrue(discrete.process_product_matches(left, right))
        self.assertEqual(discrete.rail_dot((-1, 0, 1), (1, 1, -1)), -2)
        lattice = discrete.trit_matrix_multiply(((1, -1),), ((1,), (1,)))
        process = discrete.rail_matrix_multiply(((1, -1),), ((1,), (1,)))
        self.assertEqual(lattice, ((1,),))
        self.assertEqual(process, ((0,),))

    def test_process_oracle_does_not_own_max_abs_err(self) -> None:
        # Local Dual-Rail integer oracle is not a substitute for the VM gate.
        import t81.discrete_process as process

        self.assertFalse(hasattr(process, "max_abs_err"))
        self.assertFalse(hasattr(discrete, "max_abs_err"))
        process_doc = process.__doc__ or ""
        self.assertIn("max_abs_err", process_doc)
        self.assertIn("Do not pass", process_doc)
        result = discrete.rail_dot((-1, 0, 1), (1, 1, -1))
        self.assertIsInstance(result, int)
        self.assertEqual(result, -2)


if __name__ == "__main__":
    unittest.main()
