"""Grammars in Chomsky form, finite automata, transducers, and a step-bounded Turing machine."""

from __future__ import annotations

from collections import deque
from typing import Hashable, Iterable, Mapping, Sequence

State = Hashable
Symbol = Hashable


def cyk_accepts(
    binary: Iterable[tuple[str, str, str]],
    terminal: Iterable[tuple[str, str]],
    start: str,
    word: str,
) -> bool:
    """Cocke-Younger-Kasami membership for a grammar in Chomsky normal form.

    `binary` contains (A, B, C) for A -> B C. `terminal` contains (A, symbol) for A -> symbol.
    The empty word is rejected; Chomsky normal form has no empty production here.
    """
    if word == "":
        return False
    term_vars: dict[str, set[str]] = {}
    for variable, symbol in terminal:
        term_vars.setdefault(symbol, set()).add(variable)
    binary_vars: dict[tuple[str, str], set[str]] = {}
    for head, left, right in binary:
        binary_vars.setdefault((left, right), set()).add(head)
    size = len(word)
    table: list[list[set[str]]] = [[set() for _ in range(size)] for _ in range(size)]
    for index, symbol in enumerate(word):
        table[index][index] = set(term_vars.get(symbol, ()))
    for length in range(2, size + 1):
        for start_index in range(size - length + 1):
            end_index = start_index + length - 1
            for split in range(start_index, end_index):
                for left in table[start_index][split]:
                    for right in table[split + 1][end_index]:
                        table[start_index][end_index] |= binary_vars.get((left, right), set())
    return start in table[0][size - 1]


class FiniteAutomaton:
    """Deterministic or nondeterministic automaton. `epsilon` is the empty-move symbol, if any."""

    def __init__(
        self,
        states: Iterable[State],
        alphabet: Iterable[Symbol],
        transitions: Mapping[tuple[State, Symbol], Iterable[State]],
        start: State,
        accept: Iterable[State],
        epsilon: Symbol | None = None,
    ):
        self.states = frozenset(states)
        self.alphabet = frozenset(alphabet)
        self.transitions = {key: frozenset(dests) for key, dests in transitions.items()}
        self.start = start
        self.accept = frozenset(accept)
        self.epsilon = epsilon
        if start not in self.states or not self.accept <= self.states:
            raise ValueError("start and accept states must belong to the state set")
        for (state, symbol), dests in self.transitions.items():
            if state not in self.states or not dests <= self.states:
                raise ValueError("transition mentions an unknown state")
            if symbol != epsilon and symbol not in self.alphabet:
                raise ValueError("transition symbol is not in the alphabet")

    def _closure(self, states: Iterable[State]) -> frozenset[State]:
        if self.epsilon is None:
            return frozenset(states)
        seen = set(states)
        stack = list(seen)
        while stack:
            state = stack.pop()
            for nxt in self.transitions.get((state, self.epsilon), ()):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        return frozenset(seen)

    def accepts(self, word: Sequence[Symbol]) -> bool:
        current = self._closure((self.start,))
        for symbol in word:
            if symbol == self.epsilon:
                raise ValueError("the empty-move symbol is not a word symbol")
            nxt: set[State] = set()
            for state in current:
                nxt |= set(self.transitions.get((state, symbol), ()))
            current = self._closure(nxt)
            if not current:
                return False
        return bool(current & self.accept)

    def determinize(self, *, limit: int = 256) -> "FiniteAutomaton":
        """Subset construction. Raises when the deterministic state count would exceed `limit`."""
        alphabet = tuple(sorted((symbol for symbol in self.alphabet if symbol != self.epsilon), key=repr))
        start = self._closure((self.start,))
        seen = {start}
        queue: deque[frozenset[State]] = deque([start])
        transitions: dict[tuple[frozenset[State], Symbol], frozenset[frozenset[State]]] = {}
        while queue:
            current = queue.popleft()
            if len(seen) > limit:
                raise ValueError(f"determinization exceeds {limit} states")
            for symbol in alphabet:
                nxt: set[State] = set()
                for state in current:
                    nxt |= set(self.transitions.get((state, symbol), ()))
                dest = self._closure(nxt)
                transitions[(current, symbol)] = frozenset((dest,))
                if dest not in seen:
                    seen.add(dest)
                    queue.append(dest)
        accept = {state for state in seen if state & self.accept}
        return FiniteAutomaton(seen, alphabet, transitions, start, accept)


def recognizes(automaton: FiniteAutomaton, word: Sequence[Symbol]) -> bool:
    return automaton.accepts(word)


class MooreMachine:
    """Output depends on the state entered after each input symbol."""

    def __init__(
        self,
        states: Iterable[State],
        alphabet: Iterable[Symbol],
        transitions: Mapping[tuple[State, Symbol], State],
        start: State,
        output: Mapping[State, object],
    ):
        self.states = frozenset(states)
        self.alphabet = frozenset(alphabet)
        self.transitions = dict(transitions)
        self.start = start
        self.output = dict(output)
        if start not in self.states or set(self.output) != set(self.states):
            raise ValueError("Moore machine needs an output for every state")

    def transduce(self, word: Sequence[Symbol]) -> tuple[object, ...]:
        state = self.start
        outputs = []
        for symbol in word:
            try:
                state = self.transitions[(state, symbol)]
            except KeyError as exc:
                raise ValueError("missing Moore transition") from exc
            outputs.append(self.output[state])
        return tuple(outputs)


class MealyMachine:
    """Output depends on the transition taken for each input symbol."""

    def __init__(
        self,
        states: Iterable[State],
        alphabet: Iterable[Symbol],
        transitions: Mapping[tuple[State, Symbol], tuple[State, object]],
        start: State,
    ):
        self.states = frozenset(states)
        self.alphabet = frozenset(alphabet)
        self.transitions = dict(transitions)
        self.start = start
        if start not in self.states:
            raise ValueError("start state is unknown")

    def transduce(self, word: Sequence[Symbol]) -> tuple[object, ...]:
        state = self.start
        outputs = []
        for symbol in word:
            try:
                state, output = self.transitions[(state, symbol)]
            except KeyError as exc:
                raise ValueError("missing Mealy transition") from exc
            outputs.append(output)
        return tuple(outputs)


def moore_transduce(machine: MooreMachine, word: Sequence[Symbol]) -> tuple[object, ...]:
    return machine.transduce(word)


def run_turing(
    transitions: Mapping[tuple[object, object], tuple[object, int, object]],
    start: object,
    halt_states: Iterable[object],
    tape: Sequence[object],
    *,
    blank: object = "_",
    head: int = 0,
    limit: int = 10000,
) -> tuple[str, tuple[object, ...], int, int, object]:
    """Run a single-tape machine. Returns (status, tape, steps, head, state).

    status is 'halt', 'limit', or 'stuck'. `limit` bounds the number of steps.
    A move of -1, 0, or +1 shifts the head. The tape grows with `blank`.
    """
    if limit < 0:
        raise ValueError("limit must be >= 0")
    cells = list(tape) or [blank]
    state = start
    halts = set(halt_states)
    steps = 0
    while state not in halts:
        if steps >= limit:
            return ("limit", tuple(cells), steps, head, state)
        if head < 0:
            cells.insert(0, blank)
            head = 0
        elif head >= len(cells):
            cells.append(blank)
        symbol = cells[head]
        action = transitions.get((state, symbol))
        if action is None:
            return ("stuck", tuple(cells), steps, head, state)
        write, move, state = action
        if move not in (-1, 0, 1):
            raise ValueError("tape move must be -1, 0, or +1")
        cells[head] = write
        head += move
        steps += 1
    return ("halt", tuple(cells), steps, head, state)


def to_chomsky_normal_form(
    productions: Sequence[tuple[str, tuple[str, ...]]],
    start: str,
    terminals: Iterable[str],
) -> tuple[tuple[tuple[str, str, str], ...], tuple[tuple[str, str], ...], str]:
    """Convert a context-free grammar to Chomsky normal form.

    Returns (binary productions A->BC, terminal productions A->a, new start).
    The empty word is dropped; membership of non-empty words is unchanged.
    """
    terminal_set = set(terminals)
    counter = 0

    def fresh(prefix: str) -> str:
        nonlocal counter
        counter += 1
        name = f"{prefix}{counter}"
        return name

    start0 = fresh("S")
    prods = [(start0, (start,))] + [(head, tuple(rhs)) for head, rhs in productions]

    def variables_of(items: Sequence[tuple[str, tuple[str, ...]]]) -> set[str]:
        found = {head for head, _rhs in items}
        for _head, rhs in items:
            for symbol in rhs:
                if symbol not in terminal_set:
                    found.add(symbol)
        return found

    nullable: set[str] = set()
    changed = True
    while changed:
        changed = False
        for head, rhs in prods:
            if head not in nullable and all(symbol in nullable for symbol in rhs):
                nullable.add(head)
                changed = True
    expanded: list[tuple[str, tuple[str, ...]]] = []
    for head, rhs in prods:
        positions = [index for index, symbol in enumerate(rhs) if symbol in nullable]
        for mask in range(1 << len(positions)):
            drop = {positions[bit] for bit in range(len(positions)) if (mask >> bit) & 1}
            new_rhs = tuple(symbol for index, symbol in enumerate(rhs) if index not in drop)
            if new_rhs:
                expanded.append((head, new_rhs))
    prods = list(dict.fromkeys(expanded))
    variables = variables_of(prods)
    reaches = {variable: {variable} for variable in variables}
    changed = True
    while changed:
        changed = False
        for head, rhs in prods:
            if len(rhs) == 1 and rhs[0] in variables:
                for target in list(reaches[rhs[0]]):
                    if target not in reaches[head]:
                        reaches[head].add(target)
                        changed = True
    nonunit: list[tuple[str, tuple[str, ...]]] = []
    for head, rhs in prods:
        if len(rhs) == 1 and rhs[0] in variables:
            continue
        for source, targets in reaches.items():
            if head in targets:
                nonunit.append((source, rhs))
    prods = list(dict.fromkeys(nonunit))
    term_var: dict[str, str] = {}
    rewritten: list[tuple[str, tuple[str, ...]]] = []
    for head, rhs in prods:
        if len(rhs) == 1:
            rewritten.append((head, rhs))
            continue
        new_rhs = []
        for symbol in rhs:
            if symbol in terminal_set:
                if symbol not in term_var:
                    term_var[symbol] = fresh("T")
                    rewritten.append((term_var[symbol], (symbol,)))
                new_rhs.append(term_var[symbol])
            else:
                new_rhs.append(symbol)
        rewritten.append((head, tuple(new_rhs)))
    binary: list[tuple[str, str, str]] = []
    terminal_rules: list[tuple[str, str]] = []
    for head, rhs in rewritten:
        if len(rhs) == 1 and rhs[0] in terminal_set:
            terminal_rules.append((head, rhs[0]))
            continue
        if len(rhs) < 2:
            raise ValueError("a unit or empty production remained")
        symbols = list(rhs)
        current = head
        while len(symbols) > 2:
            nxt = fresh("B")
            binary.append((current, symbols[0], nxt))
            current = nxt
            symbols = symbols[1:]
        binary.append((current, symbols[0], symbols[1]))
    return tuple(binary), tuple(terminal_rules), start0


def regex_to_automaton(expression: tuple) -> FiniteAutomaton:
    """Thompson automaton for an expression tree of symbol, concat, union, and star."""
    epsilon = ""
    counter = 0
    transitions: dict[tuple[int, Symbol], set[int]] = {}

    def new_state() -> int:
        nonlocal counter
        counter += 1
        return counter

    def add(src: int, symbol: Symbol, dst: int) -> None:
        transitions.setdefault((src, symbol), set()).add(dst)

    def build(node: tuple) -> tuple[int, int]:
        kind = node[0]
        if kind == "symbol":
            start, accept = new_state(), new_state()
            add(start, node[1], accept)
            return start, accept
        if kind == "concat":
            left_start, left_accept = build(node[1])
            right_start, right_accept = build(node[2])
            add(left_accept, epsilon, right_start)
            return left_start, right_accept
        if kind == "union":
            start, accept = new_state(), new_state()
            for child in (node[1], node[2]):
                child_start, child_accept = build(child)
                add(start, epsilon, child_start)
                add(child_accept, epsilon, accept)
            return start, accept
        if kind == "star":
            start, accept = new_state(), new_state()
            inner_start, inner_accept = build(node[1])
            add(start, epsilon, inner_start)
            add(start, epsilon, accept)
            add(inner_accept, epsilon, inner_start)
            add(inner_accept, epsilon, accept)
            return start, accept
        raise ValueError(f"unknown expression {kind!r}")

    start, accept = build(expression)
    states = {start, accept}
    alphabet = set()
    frozen: dict[tuple[State, Symbol], frozenset[State]] = {}
    for (src, symbol), dests in transitions.items():
        states.add(src)
        states.update(dests)
        if symbol != epsilon:
            alphabet.add(symbol)
        frozen[(src, symbol)] = frozenset(dests)
    return FiniteAutomaton(states, alphabet, frozen, start, (accept,), epsilon=epsilon)


def minimize_dfa(automaton: FiniteAutomaton) -> FiniteAutomaton:
    """Hopcroft-style partition refinement. The automaton must be a total DFA."""
    alphabet = tuple(sorted(automaton.alphabet, key=repr))

    def destination(state: State, symbol: Symbol) -> State:
        found = automaton.transitions.get((state, symbol), frozenset())
        if len(found) != 1:
            raise ValueError("minimize_dfa requires exactly one destination per symbol")
        return next(iter(found))

    accept = frozenset(state for state in automaton.states if state in automaton.accept)
    reject = frozenset(automaton.states - accept)
    partitions = [part for part in (accept, reject) if part]
    changed = True
    while changed:
        changed = False
        refined: list[frozenset[State]] = []
        for part in partitions:
            buckets: dict[tuple[int, ...], set[State]] = {}
            for state in part:
                signature = tuple(
                    next(index for index, group in enumerate(partitions) if destination(state, symbol) in group)
                    for symbol in alphabet
                )
                buckets.setdefault(signature, set()).add(state)
            if len(buckets) > 1:
                changed = True
            refined.extend(frozenset(group) for group in buckets.values())
        partitions = refined
    block_of = {state: part for part in partitions for state in part}
    start = block_of[automaton.start]
    transitions = {}
    for part in partitions:
        representative = next(iter(part))
        for symbol in alphabet:
            transitions[(part, symbol)] = frozenset((block_of[destination(representative, symbol)],))
    accept_blocks = {part for part in partitions if part & automaton.accept}
    return FiniteAutomaton(partitions, alphabet, transitions, start, accept_blocks)


def automata_equivalent(left: FiniteAutomaton, right: FiniteAutomaton) -> bool:
    """True when two automata accept the same language, after determinization and minimization."""
    minimized_left = minimize_dfa(left.determinize())
    minimized_right = minimize_dfa(right.determinize())
    if minimized_left.alphabet != minimized_right.alphabet:
        return False
    alphabet = tuple(sorted(minimized_left.alphabet, key=repr))
    pair_start = (minimized_left.start, minimized_right.start)
    seen = {pair_start}
    queue: deque[tuple[State, State]] = deque([pair_start])
    while queue:
        left_state, right_state = queue.popleft()
        left_accept = left_state in minimized_left.accept
        right_accept = right_state in minimized_right.accept
        if left_accept != right_accept:
            return False
        for symbol in alphabet:
            left_next = next(iter(minimized_left.transitions[(left_state, symbol)]))
            right_next = next(iter(minimized_right.transitions[(right_state, symbol)]))
            pair = (left_next, right_next)
            if pair not in seen:
                seen.add(pair)
                queue.append(pair)
    return True


def pumping_length(automaton: FiniteAutomaton) -> int:
    """A pumping length for the automaton's language: the number of states in its DFA."""
    return len(automaton.determinize().states)
