"""Check whether the example mutants in reports/break_attempts.txt behave differently from the canonical solution
on inputs HumanEval's tests do not use. Prints canonical vs mutant output per input."""

def is_prime(n, lt="<", bound=2, sub=1):
    if (n < bound) if lt == "<" else (n <= bound):
        return False
    for k in range(2, n - sub):
        if n % k == 0:
            return False
    return True

def fib4(n, lt="<", bound=4):
    results = [0, 0, 2, 0]
    if (n < bound) if lt == "<" else (n <= bound):
        return results[n]
    for _ in range(4, n + 1):
        results.append(results[-1] + results[-2] + results[-3] + results[-4])
        results.pop(0)
    return results[-1]

def run(f, *a, **kw):
    try:
        return f(*a, **kw)
    except Exception as e:
        return f"{type(e).__name__}"

cases = [
    ("HumanEval/31  n < 2  -> n <= 2", lambda n: run(is_prime, n), lambda n: run(is_prime, n, lt="<="), range(0, 8)),
    ("HumanEval/31  n - 1  -> n - 0", lambda n: run(is_prime, n), lambda n: run(is_prime, n, sub=0), range(0, 30)),
    ("HumanEval/31  n < 2  -> n < 3", lambda n: run(is_prime, n), lambda n: run(is_prime, n, bound=3), range(0, 8)),
    ("HumanEval/46  n < 4  -> n <= 4", lambda n: run(fib4, n), lambda n: run(fib4, n, lt="<="), range(0, 9)),
    ("HumanEval/46  n < 4  -> n < 3", lambda n: run(fib4, n), lambda n: run(fib4, n, bound=3), range(0, 9)),
]
for name, canon, mutant, inputs in cases:
    diffs = [(n, canon(n), mutant(n)) for n in inputs if canon(n) != mutant(n)]
    verdict = "BEHAVES DIFFERENTLY" if diffs else "no difference on these inputs (possibly equivalent)"
    print(f"{name}: {verdict}")
    for n, c, m in diffs:
        print(f"    input {n}: canonical {c!r}, mutant {m!r}")
