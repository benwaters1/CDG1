# -*- coding: utf-8 -*-
"""Every schema the app asks Claude to answer in fits Anthropic's limits.

11 December 2026, the first morning the inbox reader ran on the real accounts
inbox: 46 documents taken in, and every one came back "not read after 3
tries", Anthropic answering 400 -- "Schemas contains too many parameters with
union types (20 parameters with type arrays or any)". Structured outputs
allow 16 parameters that may be null (a type list such as ["string", "null"],
or anyOf) in one request, and 24 not marked required, counting the ones
inside an array's items. The receipt readers' schema had 20, so no
photograph, PDF or invoice email could ever be read -- and no test could see
it: every suite stands the reader in, and the one that drives the real
function through a stand-in client (test_claude_answers) accepts any schema.

So this counts the way the API counts. Every call to claude_structured in the
source is found and its schema resolved -- a named constant, a literal written
at the call, one built in the function that sends it, or one passed through a
helper, followed to each caller -- so a
new reader is counted the day it is written. The receipt readers are also
driven through a stand-in client that refuses an over-limit schema as
Anthropic does, and that answers the empty strings the plain-text check
fields now come back as, which must arrive as None.

Nothing reaches the network: the harness refuses anthropic.Anthropic at
import, and this replaces it only inside each check.
"""
import ast
import copy
import json

from _harness import Suite
import _harness

m = _harness.m

UNION_LIMIT = 16
OPTIONAL_LIMIT = 24


def count(schema, path=""):
    """(union-typed parameters, optional parameters) as lists of paths, the
    way the API counts them: nested objects and array items included."""
    unions, optional = [], []
    if not isinstance(schema, dict):
        return unions, optional
    required = set(schema.get("required") or [])
    for key, sub in (schema.get("properties") or {}).items():
        where = f"{path}.{key}" if path else key
        if isinstance(sub, dict) and (isinstance(sub.get("type"), list) or "anyOf" in sub):
            unions.append(where)
        if key not in required:
            optional.append(where)
        u, o = count(sub, where)
        unions += u
        optional += o
    if isinstance(schema.get("items"), dict):
        u, o = count(schema["items"], path + "[]")
        unions += u
        optional += o
    for alternative in schema.get("anyOf") or []:
        u, o = count(alternative, path)
        unions += u
        optional += o
    return unions, optional


def _resolve(node):
    """A schema argument as the app would send it, or None."""
    if isinstance(node, ast.Name):
        value = getattr(m, node.id, None)
        return node.id, value if isinstance(value, dict) else None
    if isinstance(node, ast.Dict):
        try:
            return "written at the call", ast.literal_eval(node)
        except ValueError:
            return "written at the call", None
    return (ast.dump(node)[:50] if node is not None else "no schema"), None


class _Placeholders(ast.NodeTransformer):
    """What is worked out as the call is made -- the owner's categories an
    answer must be one of, list(labels) -- as an empty list: the limits count
    parameters, not the words one of them may take."""

    def visit_Call(self, node):
        return ast.copy_location(ast.List(elts=[], ctx=ast.Load()), node)


def _local_schema(fn, name):
    """A schema built in the function that sends it (`schema = {...}`), as
    the category pickers build theirs around the owner's list, or None. They
    went unread from 11 Dec 2026, when the first was written, until this."""
    for node in ast.walk(fn):
        if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict)
                and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)):
            try:
                return ast.literal_eval(_Placeholders().visit(copy.deepcopy(node.value)))
            except ValueError:
                return None
    return None


def schemas_in_source():
    """{(line, name): schema or None} for every claude_structured call in
    app.py, a schema passed through helpers followed to each place it is named
    -- through however many: from 15 Dec 2026 the receipt readers' go through
    _receipt_listing and then receipt_claude_structured."""
    tree = ast.parse(open(m.__file__, encoding="utf-8").read())
    functions = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    # Each call, and the function it is made in: the innermost, as a nested
    # function is walked after the one around it.
    made_in = {}
    for fn in functions.values():
        for node in ast.walk(fn):
            if isinstance(node, ast.Call):
                made_in[node] = fn
    calls_of = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            calls_of.setdefault(node.func.id, []).append(node)

    def params_of(fn):
        return [a.arg for a in fn.args.args] + [a.arg for a in fn.args.kwonlyargs]

    def given_to(call, fn, name):
        arg = next((k.value for k in call.keywords if k.arg == name), None)
        positional = [a.arg for a in fn.args.args]
        if arg is None and name in positional and len(call.args) > positional.index(name):
            arg = call.args[positional.index(name)]
        return arg

    found = {}

    def through(fn, name, via, depth=0):
        callers = calls_of.get(fn.name, [])
        if not callers:
            found[(fn.lineno, f"{fn.name}'s {name}, never called")] = None
        for call in callers:
            arg = given_to(call, fn, name)
            outer = made_in.get(call)
            if (isinstance(arg, ast.Name) and outer is not None and arg.id in params_of(outer)
                    and depth < 5):
                through(outer, arg.id, via + [outer.name], depth + 1)
                continue
            label, schema = _resolve(arg)
            found[(call.lineno, f"{label}, through {' and '.join(via)}")] = schema

    for fn in functions.values():
        for node in ast.walk(fn):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == "claude_structured"):
                continue
            given = next((k.value for k in node.keywords if k.arg == "schema"), None)
            if isinstance(given, ast.Name) and given.id in params_of(fn):
                # Passed through: what every caller of this helper hands it.
                through(fn, given.id, [fn.name])
            else:
                name, schema = _resolve(given)
                if schema is None and isinstance(given, ast.Name):
                    local = _local_schema(fn, given.id)
                    if local is not None:
                        name, schema = f"{fn.name}'s {given.id}", local
                found[(node.lineno, name)] = schema
    return found


def _answer(text, stop="end_turn"):
    block = type("Block", (), {"type": "text", "text": text})()
    return type("Reply", (), {"content": [block], "stop_reason": stop})()


class OverTheLimit(Exception):
    pass


def _client_like_anthropic(payload, seen):
    """A client that refuses an over-limit schema as Anthropic does, and
    otherwise answers with the payload as the reply's text."""

    class _Client:
        def __init__(self, **kw):
            self.messages = self

        def create(self, **kw):
            schema = kw.get("output_config", {}).get("format", {}).get("schema")
            seen.append(schema)
            unions, optional = count(schema)
            if len(unions) > UNION_LIMIT:
                raise OverTheLimit(
                    "Error code: 400 - Schemas contains too many parameters with union types "
                    f"({len(unions)} parameters with type arrays or any)")
            if len(optional) > OPTIONAL_LIMIT:
                raise OverTheLimit(f"Error code: 400 - too many optional parameters ({len(optional)})")
            return _answer(json.dumps(payload))
    return _Client


BLANKS = {"total_label": "", "total_as_printed": " ", "iban": "", "payment_reference": "",
          "vendor_vat_number": "", "doubts": ""}


def run():
    s = Suite("Every schema sent to Claude fits Anthropic's limits")

    s.section("Every request the app makes, counted as Anthropic counts it")
    found = schemas_in_source()
    unread = [f"line {line}: {name}" for (line, name), schema in found.items() if schema is None]
    s.check("every call to claude_structured is found, and its schema read",
            len(found) >= 12 and not unread, detail=f"{len(found)} found; unread: {unread}")
    counted = {}
    for (line, name), schema in sorted(found.items()):
        if schema is None:
            continue
        unions, optional = count(schema)
        counted[name] = (line, unions, optional)
    over = {name: f"line {line}: {len(u)} that may be null {u}" for name, (line, u, o)
            in counted.items() if len(u) > UNION_LIMIT}
    s.check(f"none has more than {UNION_LIMIT} parameters that may be null",
            not over, detail=json.dumps(over, ensure_ascii=False)[:600])
    over = {name: f"line {line}: {len(o)} optional {o}" for name, (line, u, o)
            in counted.items() if len(o) > OPTIONAL_LIMIT}
    s.check(f"nor more than {OPTIONAL_LIMIT} that are optional",
            not over, detail=json.dumps(over, ensure_ascii=False)[:600])
    s.check("the three receipt readers among them",
            all(any(want in name for name in counted)
                for want in ("RECEIPT_SCHEMA", "RECEIPTS_IN_PHOTO_SCHEMA", "RECEIPTS_IN_PDF_SCHEMA")),
            detail=str(sorted(counted)))

    s.section("The receipt readers, through a client that refuses as Anthropic does")
    was_anth, was_conf = m.anthropic.Anthropic, m.claude_configured
    m.claude_configured = lambda: True
    try:
        seen = []
        m.anthropic.Anthropic = _client_like_anthropic({}, seen)
        too_many = {"type": "object", "additionalProperties": False,
                    "properties": {f"f{i}": {"type": ["string", "null"]} for i in range(17)},
                    "required": [f"f{i}" for i in range(17)]}
        try:
            m.anthropic.Anthropic().messages.create(output_config={"format": {"schema": too_many}})
            refused = False
        except OverTheLimit:
            refused = True
        s.check("the stand-in refuses seventeen that may be null, as Anthropic refused twenty",
                refused)

        seen = []
        m.anthropic.Anthropic = _client_like_anthropic(
            {"vendor_name": "Leclerc", "spent_on": "2026-12-10", "amount": 42.5,
             "unreadable": False, "vat_lines": [], **BLANKS}, seen)
        got = _harness.REAL_READ_RECEIPT(b"not-really-an-image")
        s.check("a photograph is read, not refused",
                bool(got) and got.get("vendor_name") == "Leclerc",
                detail=f"{getattr(m._LAST_RECEIPT_READ, "why", None) if not got else ''} {seen and len(count(seen[0])[0])}")
        s.check("and a check field it left empty arrives as None, as when it could answer null",
                bool(got) and all(got.get(k) is None for k in BLANKS),
                detail=repr({k: (got or {}).get(k) for k in BLANKS}))

        for schema_name, what in (("RECEIPTS_IN_PHOTO_SCHEMA", "photograph"),
                                  ("RECEIPTS_IN_PDF_SCHEMA", "PDF")):
            seen = []
            m.anthropic.Anthropic = _client_like_anthropic(
                {"receipts": [{"vendor_name": "Leclerc", "amount": 42.5, **BLANKS}]}, seen)
            got = m._receipt_listing({"type": "text", "text": "x"}, getattr(m, schema_name),
                                     "system", "ask", what)
            s.check(f"several receipts in one {what} are read, not refused",
                    bool(got) and got["receipts"][0].get("vendor_name") == "Leclerc",
                    detail=str(getattr(m._LAST_RECEIPT_READ, "why", None)))
            s.check(f"and each one's empty check fields arrive as None",
                    bool(got) and all(got["receipts"][0].get(k) is None for k in BLANKS),
                    detail=repr(got and {k: got["receipts"][0].get(k) for k in BLANKS}))
    finally:
        m.anthropic.Anthropic = was_anth
        m.claude_configured = was_conf

    s.section("Every field the receipt readers ask for is required, null when it is not there")
    for name in ("RECEIPT_SCHEMA", "RECEIPTS_IN_PHOTO_SCHEMA", "RECEIPTS_IN_PDF_SCHEMA"):
        optional = count(getattr(m, name))[1]
        s.check(f"{name} has no optional field: optional fields are what make a schema "
                "too complex, and with ten it refused every receipt on 15 Dec 2026",
                not optional, detail=", ".join(optional))
    box = m.RECEIPTS_IN_PDF_SCHEMA["properties"]["receipts"]["items"]["properties"]["box"]
    s.check("a field that could be left out but not be null may now be null: the box of a "
            "document alone on its page of a PDF",
            any(alt.get("type") == "null" for alt in box.get("anyOf") or [])
            and "left" in m.json.dumps(box))
    kinds = m.RECEIPT_SCHEMA["properties"]["kind"]
    s.check("and one with a list of answers keeps its list, not a null beside it",
            "enum" in kinds and "anyOf" not in kinds)

    s.section("Only an empty check field is taken as nothing printed")
    reading = m.receipt_blanks_to_none({"iban": "FR76 3000", "doubts": "", "vendor_name": ""})
    s.check("a printed one is kept, an empty one is None",
            reading["iban"] == "FR76 3000" and reading["doubts"] is None)
    s.check("and a field outside the check fields is left as it came",
            reading["vendor_name"] == "")
    return s


if __name__ == "__main__":
    print(run().report())
