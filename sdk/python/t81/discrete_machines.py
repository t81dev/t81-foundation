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
