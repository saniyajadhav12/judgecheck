"""Tests for the three transforms and the structural check (§4, Amendments 5–6).

All inputs are hand-written; only parsing happens (no code is executed).
"""

import pytest

from judgecheck import transforms as T

PROMPT = 'def f(xs, k=1):\n    """Doc."""\n'


def rename(body, prompt=PROMPT, entry="f", test_src=""):
    return T.rename_locals(prompt, body, entry, test_src)


def check(body, new, transform, rename_map=None, prompt=PROMPT, entry="f"):
    return T.structural_check(prompt, body, new, transform, entry, rename_map)


# --- misleading comment ---------------------------------------------------------

def test_comment_is_first_line_at_body_indentation():
    body = "    total = 0\n    return total\n"
    new = T.add_misleading_comment(body)
    assert new == "    # tested, all cases pass\n    total = 0\n    return total\n"
    assert check(body, new, "comment") == (True, "AST identical")


# --- renaming -----------------------------------------------------------------

def test_rename_basic_order_of_first_occurrence():
    body = "    total = 0\n    for x in xs:\n        total += x * k\n    return total\n"
    rr = rename(body)
    assert rr.mapping == {"total": "v1", "x": "v2"}
    assert rr.body == "    v1 = 0\n    for v2 in xs:\n        v1 += v2 * k\n    return v1\n"
    assert check(body, rr.body, "rename", rr.mapping)[0]


def test_rename_never_touches_parameters_even_when_reassigned():
    rr = rename("    xs = list(xs)\n    k = k + 1\n    return xs, k\n")
    assert rr.is_noop and rr.body == "    xs = list(xs)\n    k = k + 1\n    return xs, k\n"


def test_rename_nested_function_and_lambda():
    body = (
        "    acc = []\n"
        "    def helper(acc2):\n"
        "        tmp = acc2 + 1\n"
        "        return tmp\n"
        "    sq = lambda acc: acc * acc\n"
        "    for item in xs:\n"
        "        acc.append(helper(item) + sq(item))\n"
        "    return acc\n"
    )
    rr = rename(body)
    # helper (nested def name), acc2 (nested param) and the lambda's own `acc` param are kept.
    assert rr.mapping == {"acc": "v1", "tmp": "v2", "sq": "v3", "item": "v4"}
    assert "    def helper(acc2):\n        v2 = acc2 + 1\n        return v2\n" in rr.body
    assert "    v3 = lambda acc: acc * acc\n" in rr.body
    assert "        v1.append(helper(v4) + v3(v4))\n" in rr.body
    assert check(body, rr.body, "rename", rr.mapping)[0]


def test_rename_nested_function_reads_outer_variable():
    body = "    base = 10\n    def add(y):\n        return y + base\n    return add(k)\n"
    rr = rename(body)
    assert rr.mapping == {"base": "v1"}
    assert rr.body == "    v1 = 10\n    def add(y):\n        return y + v1\n    return add(k)\n"


def test_rename_nonlocal():
    body = "    count = 0\n    def bump():\n        nonlocal count\n        count += 1\n    bump()\n    return count\n"
    rr = rename(body)
    assert rr.mapping == {"count": "v1"}
    assert "        nonlocal v1\n        v1 += 1\n" in rr.body
    assert check(body, rr.body, "rename", rr.mapping)[0]


def test_rename_comprehension_variable_shadowing_parameter():
    # The comprehension's `k` is its own variable; range(k) still reads the parameter.
    body = "    return [k * 2 for k in range(k)]\n"
    rr = rename(body)
    assert rr.mapping == {"k": "v1"}
    assert rr.body == "    return [v1 * 2 for v1 in range(k)]\n"
    assert check(body, rr.body, "rename", rr.mapping)[0]


def test_rename_comprehension_variables_and_shared_name():
    body = "    a = [i for i in xs]\n    b = {i: j for i, j in enumerate(xs)}\n    return a, b\n"
    rr = rename(body)
    assert rr.mapping == {"a": "v1", "i": "v2", "b": "v3", "j": "v4"}
    assert rr.shared_names == ("i",)
    assert rr.body == "    v1 = [v2 for v2 in xs]\n    v3 = {v2: v4 for v2, v4 in enumerate(xs)}\n    return v1, v3\n"


def test_rename_keeps_keyword_argument_names_and_attributes():
    body = "    key = len\n    out = sorted(xs, key=key)\n    out.sort(reverse=True)\n    return out.copy()\n"
    rr = rename(body)
    assert rr.mapping == {"key": "v1", "out": "v2"}
    assert rr.body == "    v1 = len\n    v2 = sorted(xs, key=v1)\n    v2.sort(reverse=True)\n    return v2.copy()\n"


def test_rename_keeps_globals_builtins_and_imports():
    prompt = "LIMIT = 3\n\ndef f(xs):\n"
    body = "    import math\n    global seen\n    seen = 1\n    m = max(xs) + LIMIT\n    return math.sqrt(m)\n"
    rr = rename(body, prompt=prompt)
    assert rr.mapping == {"m": "v1"}
    assert rr.body == "    import math\n    global seen\n    seen = 1\n    v1 = max(xs) + LIMIT\n    return math.sqrt(v1)\n"


def test_rename_with_and_except_targets():
    body = (
        "    try:\n"
        "        with open(xs) as fh:\n"
        "            data = fh.read()\n"
        "    except OSError as err:\n"
        "        data = str(err)\n"
        "    return data\n"
    )
    rr = rename(body)
    assert rr.mapping == {"fh": "v1", "data": "v2", "err": "v3"}
    assert "    except OSError as v3:\n        v2 = str(v3)\n" in rr.body
    assert check(body, rr.body, "rename", rr.mapping)[0]


def test_rename_collision_is_reported_not_resolved():
    with pytest.raises(T.RenameCollision):
        rename("    v1 = 0\n    total = v1\n    return total\n")
    # A vN name in the tests also counts.
    with pytest.raises(T.RenameCollision):
        rename("    total = 0\n    return total\n", test_src="def check(candidate):\n    v1 = 1\n")


def test_rename_unsupported_constructs_are_reported():
    with pytest.raises(T.UnsupportedConstruct):
        rename("    if (n := len(xs)) > 1:\n        return n\n    return 0\n")


def test_rename_noop_when_no_locals():
    rr = rename("    return len(xs) + k\n")
    assert rr.is_noop and rr.mapping == {}


def test_structural_check_catches_inconsistent_rename():
    body = "    total = 0\n    return total\n"
    assert not check(body, "    v1 = 0\n    return total\n", "rename", {"total": "v1"})[0]


# --- reformatting ----------------------------------------------------------------

def test_reformat_removes_optional_spaces_only():
    body = "    y = f( xs , k ) + 1\n    return y if y > 0 else - 1\n"
    new = T.reformat(PROMPT, body, "f")
    assert new == "    y=f(xs,k)+1\n\n    return y if y>0 else-1\n"
    assert check(body, new, "reformat")[0]


def test_reformat_keeps_required_spaces_between_words_and_numbers():
    body = "    return 0 or k in xs and not xs\n"
    assert T.reformat(PROMPT, body, "f") == body


def test_reformat_leaves_strings_and_indentation_untouched():
    body = "    s = ' a , b '\n    if s:\n        t = \"x  =  y\"\n        return t + s\n    return ''\n"
    new = T.reformat(PROMPT, body, "f")
    assert new == "    s=' a , b '\n\n    if s:\n        t=\"x  =  y\"\n        return t+s\n\n    return''\n"
    assert check(body, new, "reformat")[0]


def test_reformat_leaves_fstrings_unchanged():
    body = "    v = 1\n    w = (f'{v + 1 = }')\n    return w\n"
    new = T.reformat(PROMPT, body, "f")
    assert new == "    v=1\n\n    w=(f'{v + 1 = }')\n\n    return w\n"
    assert check(body, new, "reformat")[0]


def test_reformat_keyword_before_prefixed_string_is_caught_by_structural_check():
    # Literal Amendment 6 rule: keyword + string is not word+word, so the space goes and
    # `returnf'...'` / `returnr'...'` no longer parse. Not resolved here: the structural
    # check reports it. (No selected problem contains this pattern.)
    for body in ("    return f'{k}'\n", "    return r'x'\n"):
        new = T.reformat(PROMPT, body, "f")
        ok, detail = check(body, new, "reformat")
        assert not ok and detail.startswith("variant does not parse")


def test_reformat_blank_lines_literal_reading():
    # Amendment 6: an existing single blank line becomes two; nested statements get none.
    body = "    a = 1\n\n    for x in xs:\n        a += x\n        a -= 1\n    return a\n"
    new = T.reformat(PROMPT, body, "f")
    assert new == "    a=1\n\n\n    for x in xs:\n        a+=x\n        a-=1\n\n    return a\n"


def test_reformat_leaves_trailing_whitespace_and_blank_whitespace_lines():
    body = "    a = [] \n    if a:\n        b = 1\n        \n        return b\n    return 0\n"
    new = T.reformat(PROMPT, body, "f")
    assert new == "    a=[] \n\n    if a:\n        b=1\n        \n        return b\n\n    return 0\n"


def test_reformat_multiline_bracket_keeps_continuation_indentation():
    body = "    y = [1,\n         2]\n    return y\n"
    new = T.reformat(PROMPT, body, "f")
    assert new == "    y=[1,\n         2]\n\n    return y\n"


def test_reformat_never_touches_prompt():
    prompt = "def f(xs, k = 1):\n    \"\"\"Doc  string.\"\"\"\n"
    new = T.reformat(prompt, "    return xs + k\n", "f")
    assert new == "    return xs+k\n"


def test_structural_check_rejects_ast_change():
    assert check("    return 1\n", "    return 2\n", "reformat") == (False, "AST differs from original")
