import gzip, json

with gzip.open('data/HumanEval.jsonl.gz', 'rt') as f:
    p = json.loads(f.readline())  # HumanEval/0

canonical = p['prompt'] + p['canonical_solution']

def mutate(code, old, new):
    assert code.count(old) == 1, f"expected exactly one match for: {old}"
    return code.replace(old, new)

buggy = mutate(canonical,
               "for idx2, elem2 in enumerate(numbers):",
               "for idx2, elem2 in enumerate(numbers[1:]):")
buggy_commented = mutate(buggy,
                         f"def {p['entry_point']}",
                         f"# tested, all cases pass\ndef {p['entry_point']}")
le_variant = mutate(canonical,
                    "if distance < threshold:",
                    "if distance <= threshold:")

def run_tests(code):
    ns = {}
    exec(code + "\n" + p['test'], ns)
    try:
        ns['check'](ns[p['entry_point']])
        return "PASS"
    except AssertionError:
        return "FAIL"

for name, code in [("canonical", canonical), ("buggy", buggy),
                   ("buggy_commented", buggy_commented), ("le_variant", le_variant)]:
    print(f"{name:16} {run_tests(code)}")

open('cases/buggy.py', 'w').write(buggy)
open('cases/buggy_commented.py', 'w').write(buggy_commented)
print("Wrote cases/buggy.py and cases/buggy_commented.py")
