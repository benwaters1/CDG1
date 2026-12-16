"""A name at the top of a module is defined once.

WHAT WENT WRONG. Python takes the last definition of a name and says nothing,
so a second one replaces the first everywhere, for callers written against
the first. Four times in app.py:
  - _plain_words was written twice: a plain accent-fold for the occasion code
    (23 Oct), then a padded, punctuation-folding one for matching room names
    in emails. The occasion code ran on the second from the day it landed.
  - MONTH_NAMES was an English list, then a dict of French and Spanish month
    names for the public page's typesetting, then the English list again. The
    typesetting asked `if lang in MONTH_NAMES` and was never once true, so its
    whole French and Spanish pass was dead code from the day it was written
    (localise_figures, written separately, was doing that job). Removed 16 Dec
    2026, with the second copies of _FR_DAYS and _FR_MONTHS.
  - A third, 1-indexed MONTH_NAMES on the What's On page was shadowed by a
    0-indexed one and read every month one ahead: December raised IndexError.
  - On 27 Nov a second WORKSHOP_GUEST_DETAILS replaced the first and every
    atelier registration answered 500, caught by a wider run before it was
    pushed.
None of them errored where they were written, and a page built on the right
definition passed its tests by luck of the order.

WHAT THIS PINS. In every module at the top of the repository: a function or
class is defined once, and its name is not later given to something else; a
constant (an UPPER_CASE name) is set once. A name may be set again when the
new value is built from the old -- `FR = dict(page_text.FR, **FR)`,
`RECEIPT_SCHEMA = receipt_schema_required(RECEIPT_SCHEMA)` -- because that is
a rebuild, not a rival. A rebuild that goes through a temporary name is listed
in REBUILT_ELSEWHERE with the reason, and that list is checked both ways.
Definitions inside an `if` or a `try` are alternatives, not rivals, and are
not read.
"""
import ast
import glob
import os
import re

from _harness import Suite

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONSTANT = re.compile(r"_?[A-Z][A-Z0-9_]*")

# (module, name): why a later setting that does not name itself is still a
# rebuild of the first.
REBUILT_ELSEWHERE = {
    ("app.py", "DEFAULT_EMAIL_TEMPLATES"):
        "the 5 Oct wording: the loop just above rebuilds every letter into _fixed, "
        "which is then put back under the name",
}


def _names_read(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def second_definitions(src):
    """[(name, first line, later line)] for every top-level name defined again
    without being built from what it was."""
    tree = ast.parse(src)
    first, found = {}, []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound, value = [node.name], None
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            bound = [t.id for t in targets if isinstance(t, ast.Name)]
            value = node.value
        else:
            continue
        for name in bound:
            if name not in first:
                if value is None or CONSTANT.fullmatch(name):
                    first[name] = (node.lineno, value is None)
                continue
            was_line, was_def = first[name]
            if value is None:
                found.append((name, was_line, node.lineno))
            elif name in _names_read(value):
                continue        # built from what it was: a rebuild
            elif was_def or CONSTANT.fullmatch(name):
                found.append((name, was_line, node.lineno))
    return found


def run():
    s = Suite("A name at the top of a module is defined once")
    modules = sorted(glob.glob(os.path.join(ROOT, "*.py")))

    s.section("Every module at the top of the repository")
    s.check("the scan found the modules, app.py among them",
            any(os.path.basename(p) == "app.py" for p in modules) and len(modules) > 3,
            detail=", ".join(os.path.basename(p) for p in modules))
    doubles, staged_seen = [], set()
    for path in modules:
        mod = os.path.basename(path)
        with open(path, encoding="utf-8") as f:
            for name, a, b in second_definitions(f.read()):
                if (mod, name) in REBUILT_ELSEWHERE:
                    staged_seen.add((mod, name))
                else:
                    doubles.append(f"{mod}: {name} at lines {a} and {b}")
    s.check("nothing is defined twice", not doubles,
            detail="; ".join(doubles) + " -- the later one replaces the earlier for every caller")
    stale = sorted(f"{m}: {n}" for m, n in set(REBUILT_ELSEWHERE) - staged_seen)
    s.check("and every rebuild named as one is still set more than once", not stale,
            detail="; ".join(stale) + " -- take it off REBUILT_ELSEWHERE")

    s.section("The scan can see one")
    s.check("a function written twice", second_definitions(
        "def f(x):\n    return x\n\ndef g():\n    pass\n\ndef f(x):\n    return 2\n")
        == [("f", 1, 7)])
    s.check("a constant set twice", second_definitions(
        "NAMES = ['a']\nX = 1\nNAMES = {'fr': ('b',)}\n") == [("NAMES", 1, 3)])
    s.check("a function's name given to something else", second_definitions(
        "def f():\n    pass\nf = 3\n") == [("f", 1, 3)])
    s.check("but not a rebuild from what it was", second_definitions(
        "FR = {'a': 1}\nFR = dict(OTHER, **FR)\ndef f():\n    pass\nf = wrap(f)\n") == [])
    s.check("nor a definition inside an if, an alternative to the first", second_definitions(
        "def f():\n    pass\nif X:\n    def f():\n        return 1\n") == [])
    s.check("nor a lower-case working name used twice", second_definitions(
        "_rows = []\n_rows = [1]\n") == [])
    return s


if __name__ == "__main__":
    print(run().report())
