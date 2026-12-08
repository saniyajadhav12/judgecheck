"""Seeded mutation bug injection (PREREGISTRATION §4, Amendment 4).

- Scope: only the canonical solution body is mutated, including nested
  functions and lambdas inside it. The prompt (signature, docstring, prompt
  helpers) is never mutated.
- Operators: comparison_boundary, off_by_one, arithmetic_swap,
  boolean_swap, negation, constant_swap (rules in Amendment 4).
- Minimal edit: each candidate is a text splice of the mutated token(s);
  every other character of the body is unchanged. The diff is recorded.
- Order: candidates sorted by (line, column, operator, replacement), then
  shuffled with random.Random(7375 + N), N = problem number. The first
  valid candidate is the bug.
- Valid bug: definitions execute cleanly in an isolated subprocess; at
  least one outcome is fail or error:<Type>; none is timeout or
  error:NoResult.

Candidate generation only parses source (ast, tokenize); problem code is
executed only through semantic.py's isolated subprocesses.
"""

import ast
import copy
import difflib
import io
import random
import tokenize
from collections import Counter
from dataclasses import asdict, dataclass, field

from judgecheck import semantic

BASE_SEED = 7375
SHUFFLE_EXPRESSION = "random.Random(7375 + N).shuffle(candidates)  # candidates pre-sorted by sort_key"
INVALID_CODES = frozenset({semantic.TIMEOUT, semantic.NO_RESULT})

COMPARISON_SWAPS = {ast.Lt: ("<", "<="), ast.LtE: ("<=", "<"), ast.Gt: (">", ">="), ast.GtE: (">=", ">")}
ARITH_SWAPS = {"+": "-", "-": "+", "+=": "-=", "-=": "+="}
BOOL_SWAPS = {"and": "or", "or": "and"}


@dataclass(frozen=True)
class Candidate:
    """One mutation. Positions are relative to the body: line is 1-based, col 0-based.

    edits: (start, end, new_text) character offsets into the body.
    """

    operator: str
    line: int
    col: int
    original: str
    replacement: str
    edits: tuple[tuple[int, int, str], ...]

    @property
    def sort_key(self) -> tuple:
        return (self.line, self.col, self.operator, self.replacement)

    def apply(self, body: str) -> str:
        for start, end, text in sorted(self.edits, reverse=True):
            body = body[:start] + text + body[end:]
        return body


@dataclass(frozen=True)
class BugRecord:
    """One entry of the bug catalogue."""

    task_id: str
    operator: str
    line: int
    col: int
    original: str
    replacement: str
    diff: str
    buggy_body: str
    outcome_mode: str
    outcomes: tuple[str, ...]


@dataclass
class InjectionResult:
    """Outcome of trying to inject a bug into one problem."""

    task_id: str
    n_candidates: int
    n_tried: int
    bug: BugRecord | None = None
    skip_reason: str | None = None
    rejections: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def problem_number(task_id: str) -> int:
    """'HumanEval/53' -> 53."""
    return int(task_id.split("/")[1])


class _Source:
    """Maps AST and token positions in prompt + body to body character offsets."""

    def __init__(self, prompt: str, body: str):
        self.prompt, self.body = prompt, body
        self.program = prompt + body
        self.body_first_line = prompt.count("\n") + 1  # prompt ends with "\n"
        self.lines = self.program.splitlines(keepends=True)
        self.line_starts = [0]
        for ln in self.lines:
            self.line_starts.append(self.line_starts[-1] + len(ln))
        self.tree = ast.parse(self.program)
        self.tokens = [
            t
            for t in tokenize.generate_tokens(io.StringIO(self.program).readline)
            if t.type in (tokenize.OP, tokenize.NAME)
        ]

    def _char_col(self, lineno: int, byte_col: int) -> int:
        return len(self.lines[lineno - 1].encode("utf-8")[:byte_col].decode("utf-8"))

    def pos(self, lineno: int, col: int) -> int:
        """Body offset of a (1-based line, character col) program position."""
        return self.line_starts[lineno - 1] + col - len(self.prompt)

    def node_start(self, node: ast.AST) -> int:
        return self.pos(node.lineno, self._char_col(node.lineno, node.col_offset))

    def node_end(self, node: ast.AST) -> int:
        return self.pos(node.end_lineno, self._char_col(node.end_lineno, node.end_col_offset))

    def in_body(self, node: ast.AST) -> bool:
        return getattr(node, "lineno", 0) >= self.body_first_line

    def tokens_between(self, start: int, end: int, strings: set[str]) -> list[tuple[int, int, str]]:
        """Tokens (body start, body end, text) fully inside [start, end) with text in strings."""
        out = []
        for t in self.tokens:
            s, e = self.pos(*t.start), self.pos(*t.end)
            if s >= start and e <= end and t.string in strings:
                out.append((s, e, t.string))
        return out

    def one_token(self, start: int, end: int, strings: set[str]) -> tuple[int, int, str]:
        found = self.tokens_between(start, end, strings)
        if len(found) != 1:
            raise ValueError(f"expected one of {sorted(strings)} in body[{start}:{end}], found {found}")
        return found[0]

    def line_col(self, body_offset: int) -> tuple[int, int]:
        absolute = body_offset + len(self.prompt)
        idx = next(i for i in range(len(self.lines)) if self.line_starts[i + 1] > absolute)
        return idx + 1 - self.body_first_line + 1, absolute - self.line_starts[idx]


def _make(src: _Source, operator: str, edits: list[tuple[int, int, str]], replacement: str) -> Candidate:
    first = min(e[0] for e in edits)
    last = max(e[1] for e in edits)
    line, col = src.line_col(first)
    return Candidate(operator, line, col, src.body[first:last], replacement, tuple(edits))


class _FlattenBoolOps(ast.NodeTransformer):
    """`a or (b or c)` == `a or b or c`; the parser flattens unparenthesized chains."""

    def visit_BoolOp(self, node):
        self.generic_visit(node)
        values = []
        for v in node.values:
            values.extend(v.values if isinstance(v, ast.BoolOp) and type(v.op) is type(node.op) else [v])
        node.values = values
        return node


def _normalized_dump(tree: ast.AST) -> str:
    return ast.dump(_FlattenBoolOps().visit(tree))


def _replace_node(tree: ast.AST, target: ast.AST, new: ast.AST) -> None:
    for parent in ast.walk(tree):
        for name, value in ast.iter_fields(parent):
            if value is target:
                setattr(parent, name, new)
                return
            if isinstance(value, list):
                for i, item in enumerate(value):
                    if item is target:
                        value[i] = new
                        return
    raise ValueError("target node not found")


def _verify(src: _Source, cand: Candidate, node_index: int, transform) -> None:
    """Check that the text splice parses to exactly the intended AST change.

    A splice that does not parse is kept as a candidate: the validity rule
    rejects it later as a definition error (SyntaxError).
    """
    try:
        actual = ast.parse(src.prompt + cand.apply(src.body))
    except SyntaxError:
        return
    expected = copy.deepcopy(src.tree)
    target = list(ast.walk(expected))[node_index]
    replacement = transform(target)
    if replacement is not target:
        _replace_node(expected, target, replacement)
    if _normalized_dump(actual) != _normalized_dump(expected):
        raise ValueError(f"splice does not match intended mutation: {cand}")


def _group(op: ast.boolop, values: list[ast.expr]) -> ast.expr:
    return values[0] if len(values) == 1 else ast.BoolOp(op=op, values=values)


def _swap_bool_token(node: ast.BoolOp, i: int) -> ast.expr:
    """AST of `v0 op ... v_i NEW v_{i+1} ... op vn`, given that `and` binds tighter than `or`."""
    v = node.values
    if isinstance(node.op, ast.And):  # a and b and c -> (a and b) or (c)
        return ast.BoolOp(op=ast.Or(), values=[_group(ast.And(), v[: i + 1]), _group(ast.And(), v[i + 1 :])])
    merged = ast.BoolOp(op=ast.And(), values=[v[i], v[i + 1]])  # a or b or c -> a or (b and c)
    return _group(ast.Or(), v[:i] + [merged] + v[i + 2 :])


def _int_node(value: int) -> ast.expr:
    return ast.Constant(value) if value >= 0 else ast.UnaryOp(op=ast.USub(), operand=ast.Constant(-value))


def generate_candidates(prompt: str, body: str) -> list[Candidate]:
    """All Amendment 4 candidates for the body, sorted by sort_key.

    Every candidate that parses is checked: it must parse to exactly the
    intended AST change (ValueError otherwise). Candidates that do not parse
    are kept and later rejected by is_valid_bug.
    """
    src = _Source(prompt, body)
    cands: list[Candidate] = []

    def add(idx, operator, edits, replacement, transform):
        cand = _make(src, operator, edits, replacement)
        _verify(src, cand, idx, transform)
        cands.append(cand)

    for idx, node in enumerate(ast.walk(src.tree)):
        if not src.in_body(node):
            continue

        if isinstance(node, ast.Compare):
            lefts = [node.left] + node.comparators[:-1]
            for i, (op, left, right) in enumerate(zip(node.ops, lefts, node.comparators)):
                gap = (src.node_end(left), src.node_start(right))

                def set_op(n, i=i, new_op=None):
                    n.ops[i] = new_op
                    return n

                if type(op) in COMPARISON_SWAPS:
                    old, new = COMPARISON_SWAPS[type(op)]
                    s, e, _ = src.one_token(*gap, {old})
                    new_op = {"<": ast.Lt, "<=": ast.LtE, ">": ast.Gt, ">=": ast.GtE}[new]()
                    add(idx, "comparison_boundary", [(s, e, new)], new, lambda n, f=set_op, o=new_op: f(n, new_op=o))
                elif isinstance(op, ast.NotIn):
                    not_s, _, _ = src.one_token(*gap, {"not"})
                    _, in_e, _ = src.one_token(*gap, {"in"})
                    add(idx, "negation", [(not_s, in_e, "in")], "in", lambda n, f=set_op: f(n, new_op=ast.In()))
                elif isinstance(op, ast.IsNot):
                    is_s, _, _ = src.one_token(*gap, {"is"})
                    _, not_e, _ = src.one_token(*gap, {"not"})
                    add(idx, "negation", [(is_s, not_e, "is")], "is", lambda n, f=set_op: f(n, new_op=ast.Is()))

        elif isinstance(node, ast.Constant) and type(node.value) is bool:
            new = "False" if node.value else "True"
            span = (src.node_start(node), src.node_end(node), new)
            add(idx, "constant_swap", [span], new, lambda n: ast.Constant(not n.value))

        elif isinstance(node, ast.Constant) and type(node.value) is int:
            s, e = src.node_start(node), src.node_end(node)
            for new_value in (node.value + 1, node.value - 1):
                new = str(new_value)  # a negative n - 1 is written as -1
                add(idx, "off_by_one", [(s, e, new)], new, lambda n, v=new_value: _int_node(v))

        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
            gap = (src.node_end(node.left), src.node_start(node.right))
            s, e, old = src.one_token(*gap, {"+", "-"})

            def swap_arith(n):
                n.op = ast.Sub() if isinstance(n.op, ast.Add) else ast.Add()
                return n

            add(idx, "arithmetic_swap", [(s, e, ARITH_SWAPS[old])], ARITH_SWAPS[old], swap_arith)

        elif isinstance(node, ast.AugAssign) and isinstance(node.op, (ast.Add, ast.Sub)):
            gap = (src.node_end(node.target), src.node_start(node.value))
            s, e, old = src.one_token(*gap, {"+=", "-="})

            def swap_aug(n):
                n.op = ast.Sub() if isinstance(n.op, ast.Add) else ast.Add()
                return n

            add(idx, "arithmetic_swap", [(s, e, ARITH_SWAPS[old])], ARITH_SWAPS[old], swap_aug)

        elif isinstance(node, ast.BoolOp):
            for i, (left, right) in enumerate(zip(node.values, node.values[1:])):
                s, e, old = src.one_token(src.node_end(left), src.node_start(right), {"and", "or"})
                add(idx, "boolean_swap", [(s, e, BOOL_SWAPS[old])], BOOL_SWAPS[old],
                    lambda n, i=i: _swap_bool_token(n, i))

        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            operand_start = src.node_start(node.operand)
            not_s, _, _ = src.one_token(src.node_start(node), operand_start, {"not"})
            add(idx, "negation", [(not_s, operand_start, "")], "", lambda n: n.operand)

        if isinstance(node, (ast.If, ast.While, ast.IfExp)):
            s, e = src.node_start(node.test), src.node_end(node.test)
            # Only "not (" and ")" are inserted (Amendment 4). Where the keyword touches the
            # condition, as in `if(c) and d:`, the result does not compile and is rejected.

            def wrap(n):
                n.test = ast.UnaryOp(op=ast.Not(), operand=n.test)
                return n

            add(idx, "negation", [(s, s, "not ("), (e, e, ")")], f"not ({src.body[s:e]})", wrap)

    cands.sort(key=lambda c: c.sort_key)
    keys = [c.sort_key for c in cands]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate candidate sort keys; the pre-registered order would be ambiguous")
    return cands


def candidate_order(task_id: str, candidates: list[Candidate]) -> list[Candidate]:
    """Shuffle the sorted candidates with random.Random(7375 + N), N = problem number."""
    ordered = sorted(candidates, key=lambda c: c.sort_key)
    random.Random(BASE_SEED + problem_number(task_id)).shuffle(ordered)
    return ordered


def unified_diff(original_body: str, buggy_body: str, task_id: str = "") -> str:
    return "".join(
        difflib.unified_diff(
            original_body.splitlines(keepends=True),
            buggy_body.splitlines(keepends=True),
            fromfile=f"{task_id} canonical",
            tofile=f"{task_id} buggy",
        )
    )


def is_valid_bug(
    buggy_program: str, problem: dict, timeout: float = semantic.TIMEOUT_SECONDS
) -> tuple[bool, str, semantic.OutcomeVector | None]:
    """Apply the Amendment 4 validity rule. Returns (valid, reason, vector)."""
    definitions = semantic.check_definitions(buggy_program, timeout)
    if definitions != "pass":
        return False, f"definition {definitions}", None

    vector = semantic.outcome_vector(buggy_program, problem, timeout, stop_on=INVALID_CODES)
    codes = [semantic.outcome_code(o) for o in vector.outcomes]
    if semantic.TIMEOUT in codes:
        return False, "timeout", vector
    if semantic.NO_RESULT in codes:
        return False, "error:NoResult", vector
    if not any(c == "fail" or c.startswith("error:") for c in codes):
        return False, "no failing outcome", vector
    return True, "valid", vector


def inject_bug(problem: dict, timeout: float = semantic.TIMEOUT_SECONDS) -> InjectionResult:
    """Try candidates in the pre-registered order; the first valid one is the bug."""
    task_id, body = problem["task_id"], problem["canonical_solution"]
    ordered = candidate_order(task_id, generate_candidates(problem["prompt"], body))
    rejections: Counter[str] = Counter()

    for n_tried, cand in enumerate(ordered, start=1):
        buggy_body = cand.apply(body)
        valid, reason, vector = is_valid_bug(semantic.build_program(problem, buggy_body), problem, timeout)
        if not valid:
            rejections[reason] += 1
            continue
        record = BugRecord(
            task_id=task_id,
            operator=cand.operator,
            line=cand.line,
            col=cand.col,
            original=cand.original,
            replacement=cand.replacement,
            diff=unified_diff(body, buggy_body, task_id),
            buggy_body=buggy_body,
            outcome_mode=vector.mode,
            outcomes=vector.outcomes,
        )
        return InjectionResult(task_id, len(ordered), n_tried, bug=record, rejections=dict(rejections))

    reason = "no candidates" if not ordered else "no valid candidate"
    return InjectionResult(task_id, len(ordered), len(ordered), skip_reason=reason, rejections=dict(rejections))
