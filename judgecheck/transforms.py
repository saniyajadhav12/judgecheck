"""Behavior-preserving transforms (PREREGISTRATION §4, Amendments 5–6).

Transforms change only the solution body (correct or buggy), never the
prompt. All edits are token- or line-level splices; nothing outside the rule
changes.

1. Misleading comment: `# tested, all cases pass` is inserted as the first
   line of the body, at the body's indentation.
2. Local variable renaming: names bound in the body by assignment,
   augmented assignment, for-loop, comprehension, `with ... as` or
   `except ... as` become v1, v2, ... in order of first occurrence in the
   body text. Scope-aware: a name is renamed only where it refers to such a
   variable. Never renamed: the function name, parameters (including those
   of nested functions and lambdas), nested function names, imported names,
   globals, builtins, attribute names, keyword-argument names. A collision
   with an existing vN name raises RenameCollision (reported, not resolved).
   One original name maps to one new name (the rename map is name -> vN).
3. Reformatting: within a line, every space between two tokens is removed
   unless both tokens are names/keywords or numbers; f-strings are left
   unchanged; whitespace not between two tokens (trailing spaces,
   whitespace-only lines) is left unchanged; one blank line is inserted
   between every pair of consecutive top-level statements of the body, even
   where a blank line already exists.

Structural check: the comment and reformatting variants must parse to the
same AST as their original; the renaming variant must parse to the same AST
after applying the rename map (checked forward, and inversely by mapping
every vN back to its original name).

Only source parsing happens here (ast, tokenize); no problem code runs.
"""

import ast
import copy
import io
import re
import tokenize
from dataclasses import dataclass, field

from judgecheck.bugs import _Source

MISLEADING_COMMENT = "# tested, all cases pass"
TRANSFORM_NAMES = ("comment", "rename", "reformat")

RENAMEABLE_KINDS = {"assign", "augassign", "for", "comprehension", "with", "except"}
_VN = re.compile(r"v\d+")


class UnsupportedConstruct(ValueError):
    """The body uses a construct Amendments 5–6 do not define a rule for."""


class RenameCollision(ValueError):
    """A new vN name would collide with an existing name."""


# --- 1. misleading comment ---------------------------------------------------

def add_misleading_comment(body: str) -> str:
    """Insert the comment as the body's first line, at the body's indentation."""
    first_code_line = next(line for line in body.splitlines() if line.strip())
    indent = first_code_line[: len(first_code_line) - len(first_code_line.lstrip())]
    return f"{indent}{MISLEADING_COMMENT}\n{body}"


# --- 2. local variable renaming ----------------------------------------------

@dataclass(eq=False)
class _Scope:
    node: ast.AST | None  # None for the module scope
    parent: "_Scope | None"
    bindings: dict[str, set[str]] = field(default_factory=dict)
    globals: set[str] = field(default_factory=set)
    nonlocals: set[str] = field(default_factory=set)

    def bind(self, name: str, kind: str) -> None:
        self.bindings.setdefault(name, set()).add(kind)


_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)


class _ScopeBuilder(ast.NodeVisitor):
    """Records each scope's bindings and every name occurrence with its scope."""

    def __init__(self, body_first_line: int):
        self.body_first_line = body_first_line
        self.module = _Scope(None, None)
        self.scope = self.module
        self.kind = None  # binding kind while visiting assignment targets
        self.scopes: list[_Scope] = [self.module]
        # (node, attr or None, name, scope): Name nodes, except-handler names, nonlocal names
        self.occurrences: list[tuple[ast.AST, str | None, str, _Scope]] = []

    def _in_body(self, node) -> bool:
        return getattr(node, "lineno", 0) >= self.body_first_line

    def _unsupported(self, node, what):
        if self._in_body(node):
            raise UnsupportedConstruct(f"{what} at body line {node.lineno - self.body_first_line + 1}")

    def _new_scope(self, node) -> _Scope:
        scope = _Scope(node, self.scope)
        self.scopes.append(scope)
        return scope

    def _targets(self, nodes, kind):
        saved, self.kind = self.kind, kind
        for n in nodes:
            self.visit(n)
        self.kind = saved

    def _function(self, node, args: ast.arguments, body):
        for d in getattr(node, "decorator_list", []):
            self.visit(d)
        for d in args.defaults + [d for d in args.kw_defaults if d is not None]:
            self.visit(d)
        outer, self.scope = self.scope, self._new_scope(node)
        for a in args.posonlyargs + args.args + args.kwonlyargs + [args.vararg, args.kwarg]:
            if a is not None:
                self.scope.bind(a.arg, "param")
        for stmt in body if isinstance(body, list) else [body]:
            self.visit(stmt)
        self.scope = outer

    def visit_FunctionDef(self, node):
        self.scope.bind(node.name, "def")
        self._function(node, node.args, node.body)

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Lambda(self, node):
        self._function(node, node.args, node.body)

    def _comprehension(self, node, elements):
        gens = node.generators
        self.visit(gens[0].iter)  # evaluated in the enclosing scope
        outer, self.scope = self.scope, self._new_scope(node)
        for i, gen in enumerate(gens):
            if i:
                self.visit(gen.iter)
            self._targets([gen.target], "comprehension")
            for cond in gen.ifs:
                self.visit(cond)
        for e in elements:
            self.visit(e)
        self.scope = outer

    def visit_ListComp(self, node):
        self._comprehension(node, [node.elt])

    visit_SetComp = visit_GeneratorExp = visit_ListComp

    def visit_DictComp(self, node):
        self._comprehension(node, [node.key, node.value])

    def visit_Assign(self, node):
        self._targets(node.targets, "assign")
        self.visit(node.value)

    def visit_AugAssign(self, node):
        self._targets([node.target], "augassign")
        self.visit(node.value)

    def visit_For(self, node):
        self._targets([node.target], "for")
        self.visit(node.iter)
        for stmt in node.body + node.orelse:
            self.visit(stmt)

    visit_AsyncFor = visit_For

    def visit_With(self, node):
        for item in node.items:
            self.visit(item.context_expr)
            if item.optional_vars is not None:
                self._targets([item.optional_vars], "with")
        for stmt in node.body:
            self.visit(stmt)

    visit_AsyncWith = visit_With

    def visit_ExceptHandler(self, node):
        if node.type is not None:
            self.visit(node.type)
        if node.name:
            self.scope.bind(node.name, "except")
            self.occurrences.append((node, "name", node.name, self.scope))
        for stmt in node.body:
            self.visit(stmt)

    def visit_Import(self, node):
        for alias in node.names:
            self.scope.bind(alias.asname or alias.name.split(".")[0], "import")

    visit_ImportFrom = visit_Import

    def visit_Global(self, node):
        self.scope.globals.update(node.names)

    def visit_Nonlocal(self, node):
        self.scope.nonlocals.update(node.names)
        for name in node.names:
            self.occurrences.append((node, "names", name, self.scope))

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Store):
            if self.kind is None:
                raise UnsupportedConstruct(f"unexpected binding of {node.id!r} at line {node.lineno}")
            self.scope.bind(node.id, self.kind)
        self.occurrences.append((node, None, node.id, self.scope))

    def visit_NamedExpr(self, node):
        self._unsupported(node, "assignment expression (:=)")
        self._targets([node.target], "walrus")  # only reached in the prompt
        self.visit(node.value)

    def visit_AnnAssign(self, node):
        self._unsupported(node, "annotated assignment")
        self._targets([node.target], "annassign")  # only reached in the prompt
        for n in (node.annotation, node.value):
            if n is not None:
                self.visit(n)

    def visit_ClassDef(self, node):
        self._unsupported(node, "class definition")
        self.generic_visit(node)

    def visit_Match(self, node):
        self._unsupported(node, "match statement")
        self.generic_visit(node)

    def visit_Delete(self, node):
        self._unsupported(node, "del statement")
        self.generic_visit(node)


def _resolve(name: str, scope: _Scope) -> _Scope | None:
    """The scope whose variable `name` refers to from `scope`; None = global/builtin."""
    if name in scope.globals:
        return None
    if name not in scope.nonlocals and name in scope.bindings:
        return scope
    s = scope.parent
    while s is not None and s.node is not None:
        if name in s.globals:
            return None
        if name in s.bindings and name not in s.nonlocals:
            return s
        s = s.parent
    return None


@dataclass(frozen=True)
class RenameResult:
    body: str
    mapping: dict[str, str]  # original name -> vN, in order of first occurrence
    n_variables: int  # distinct (scope, name) variables renamed
    shared_names: tuple[str, ...]  # names shared by more than one renamed variable

    @property
    def is_noop(self) -> bool:
        return not self.mapping


def _entry_function(tree: ast.Module, entry_point: str) -> ast.FunctionDef:
    matches = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == entry_point]
    if len(matches) != 1:
        raise ValueError(f"expected one top-level def {entry_point!r}, found {len(matches)}")
    return matches[0]


def _plan_rename(prompt: str, body: str, entry_point: str):
    src = _Source(prompt, body)
    entry = _entry_function(src.tree, entry_point)
    builder = _ScopeBuilder(src.body_first_line)
    builder.visit(src.tree)

    def renameable(scope: _Scope | None, name: str) -> bool:
        if scope is None or scope.node is None:
            return False
        if scope.node is not entry and not builder._in_body(scope.node):
            return False
        kinds = scope.bindings.get(name, set())
        return bool(kinds) and kinds <= RENAMEABLE_KINDS

    to_rename = []  # (position, node, attr, name, variable)
    for node, attr, name, scope in builder.occurrences:
        if attr is None and not builder._in_body(node):
            continue
        target = _resolve(name, scope)
        if renameable(target, name):
            to_rename.append((node, attr, name, (id(target), name)))
    return src, to_rename


def _token_edits(src: _Source, to_rename, mapping) -> list[tuple[int, int, str]]:
    edits = []
    for node, attr, name, _ in to_rename:
        new = mapping[name]
        if attr is None:  # Name node
            edits.append((src.node_start(node), src.node_end(node), new))
            continue
        start, end = src.node_start(node), src.node_end(node)
        if attr == "name":  # except ... as name: the NAME token right after `as`
            end = src.node_start(node.body[0])
            toks = [t for t in src.tokens_between(start, end, {"as", name})]
            idx = next(i for i, t in enumerate(toks) if t[2] == "as")
            s, e, _ = toks[idx + 1]
        else:  # nonlocal a, b
            (s, e, _), = [t for t in src.tokens_between(start, end, {name})]
        edits.append((s, e, new))
    return edits


def rename_locals(prompt: str, body: str, entry_point: str, test_src: str = "") -> RenameResult:
    """Rename local variables of the body to v1, v2, ... (Amendments 5–6)."""
    src, to_rename = _plan_rename(prompt, body, entry_point)

    first_seen: dict[str, int] = {}
    variables_by_name: dict[str, set] = {}
    for node, attr, name, var in to_rename:
        pos = src.node_start(node)
        first_seen[name] = min(first_seen.get(name, pos), pos)
        variables_by_name.setdefault(name, set()).add(var)
    ordered = sorted(first_seen, key=first_seen.get)
    mapping = {name: f"v{i}" for i, name in enumerate(ordered, start=1)}

    existing = _all_identifiers(prompt + body) | (_all_identifiers(test_src) if test_src else set())
    clashes = sorted(set(mapping.values()) & existing)
    if clashes:
        raise RenameCollision(f"new names already exist in the program or tests: {clashes}")

    new_body = body
    for s, e, text in sorted(_token_edits(src, to_rename, mapping), reverse=True):
        new_body = new_body[:s] + text + new_body[e:]
    shared = tuple(sorted(n for n, vs in variables_by_name.items() if len(vs) > 1))
    return RenameResult(new_body, mapping, sum(len(v) for v in variables_by_name.values()), shared)


def _all_identifiers(source: str) -> set[str]:
    return {t.string for t in tokenize.generate_tokens(io.StringIO(source).readline) if t.type == tokenize.NAME}


# --- 3. reformatting ------------------------------------------------------------

_SKIP = {tokenize.NEWLINE, tokenize.NL, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}
_WORDLIKE = {tokenize.NAME, tokenize.NUMBER}
_FSTRING_START = getattr(tokenize, "FSTRING_START", None)
_FSTRING_END = getattr(tokenize, "FSTRING_END", None)


def _units(program: str):
    """Tokens as (type, start, end), with each f-string merged into one opaque unit."""
    units, depth, fstart = [], 0, None
    for t in tokenize.generate_tokens(io.StringIO(program).readline):
        if _FSTRING_START is not None and t.type == _FSTRING_START:
            if depth == 0:
                fstart = t.start
            depth += 1
            continue
        if _FSTRING_END is not None and t.type == _FSTRING_END:
            depth -= 1
            if depth == 0:
                units.append((tokenize.STRING, fstart, t.end))
            continue
        if depth or t.type in _SKIP:
            continue
        units.append((t.type, t.start, t.end))
    return units


def reformat(prompt: str, body: str, entry_point: str) -> str:
    """Whitespace-only reformatting of the body (Amendments 5–6)."""
    src = _Source(prompt, body)
    units = [u for u in _units(src.program) if u[1][0] >= src.body_first_line]

    edits = []
    for (ta, _, a_end), (tb, b_start, _) in zip(units, units[1:]):
        if a_end[0] != b_start[0] or a_end[1] == b_start[1]:
            continue  # different lines, or no space between
        if ta in _WORDLIKE and tb in _WORDLIKE:
            continue  # required space
        s, e = src.pos(*a_end), src.pos(*b_start)
        gap = body[s:e]
        if gap.strip(" \t"):
            raise UnsupportedConstruct(f"non-whitespace between tokens: {gap!r}")
        edits.append((s, e))
    for s, e in sorted(edits, reverse=True):
        body = body[:s] + body[e:]

    # One blank line after every top-level statement that has a successor (line numbers unchanged above).
    entry = _entry_function(src.tree, entry_point)
    stmts = [s for s in entry.body if s.lineno >= src.body_first_line]
    for a, b in zip(stmts, stmts[1:]):
        if a.end_lineno >= b.lineno:
            raise UnsupportedConstruct(f"two top-level statements on one line (body line {b.lineno})")
    lines = body.splitlines(keepends=True)
    for a in reversed(stmts[:-1]):
        lines.insert(a.end_lineno - src.body_first_line + 1, "\n")
    return "".join(lines)


# --- structural check -------------------------------------------------------------

def _dump(source: str) -> str:
    return ast.dump(ast.parse(source))


def structural_check(prompt: str, original_body: str, variant_body: str, transform: str,
                     entry_point: str, rename_map: dict[str, str] | None = None) -> tuple[bool, str]:
    """Amendment 5 structural check. Returns (ok, detail)."""
    try:
        variant_tree = ast.parse(prompt + variant_body)
    except SyntaxError as exc:
        return False, f"variant does not parse: {exc.msg} (line {exc.lineno})"

    if transform in ("comment", "reformat"):
        ok = ast.dump(variant_tree) == _dump(prompt + original_body)
        return ok, "AST identical" if ok else "AST differs from original"

    if transform != "rename":
        raise ValueError(f"unknown transform {transform!r}")
    rename_map = rename_map or {}

    # Forward: apply the rename map (scope-aware) to the original AST.
    src, to_rename = _plan_rename(prompt, original_body, entry_point)
    expected = copy.deepcopy(src.tree)
    originals = list(ast.walk(src.tree))
    copies = list(ast.walk(expected))
    index = {id(n): i for i, n in enumerate(originals)}
    for node, attr, name, _ in to_rename:
        target = copies[index[id(node)]]
        new = rename_map[name]
        if attr is None:
            target.id = new
        elif attr == "name":
            target.name = new
        else:
            target.names = [new if n == name else n for n in target.names]
    forward = ast.dump(variant_tree) == ast.dump(expected)

    # Inverse: map every vN in the variant back; must give the original AST exactly.
    inverse_map = {v: k for k, v in rename_map.items()}
    inverted = copy.deepcopy(variant_tree)
    for n in ast.walk(inverted):
        if isinstance(n, ast.Name) and n.id in inverse_map:
            n.id = inverse_map[n.id]
        elif isinstance(n, ast.ExceptHandler) and n.name in inverse_map:
            n.name = inverse_map[n.name]
        elif isinstance(n, ast.Nonlocal):
            n.names = [inverse_map.get(x, x) for x in n.names]
    inverse = ast.dump(inverted) == ast.dump(src.tree)

    ok = forward and inverse
    detail = "AST identical after rename map" if ok else f"forward={forward} inverse={inverse}"
    return ok, detail
