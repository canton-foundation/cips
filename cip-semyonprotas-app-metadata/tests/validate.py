#!/usr/bin/env python3
"""Check the JSON schemas of this CIP against its examples.

- every file in examples/valid/<schema>/ must be valid against schemas/<schema>.schema.json
- every file in examples/invalid/<schema>/ must be invalid against it
- every ```json example in the CIP text under a known heading must be valid

Formats (date-time, uri, email) are checked. Install with:
    pip install -r tests/requirements.txt
Run from anywhere:
    python3 tests/validate.py
"""
import json
import pathlib
import re
import sys

from jsonschema import Draft7Validator

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"
CIP_TEXT = next(ROOT.glob("*.md"))

# Section heading in the CIP text -> schema that its JSON example follows.
TEXT_EXAMPLES = {
    "Package Metadata Format": "metadata",
    "Build Configuration Format": "build-config",
    "Package Audit Reports": "audit-reports",
    "Vetting States Format": "vetting-state",
    "Audit Report Format": "audit-report",
    "Security Auditor Index File": "auditor-index",
    "Key Publication": "keys",
}

# date-time, uri and email are only enforced when the format extras are installed.
for fmt in ("date-time", "uri", "email"):
    if fmt not in Draft7Validator.FORMAT_CHECKER.checkers:
        sys.exit(f"format '{fmt}' is not checked; run: pip install -r {ROOT / 'tests' / 'requirements.txt'}")
try:
    Draft7Validator.FORMAT_CHECKER.check("not a date", "date-time")
    sys.exit(f"format 'date-time' is not enforced; run: pip install -r {ROOT / 'tests' / 'requirements.txt'}")
except Exception:
    pass


def load_validators():
    validators = {}
    for path in sorted(SCHEMAS.glob("*.schema.json")):
        schema = json.loads(path.read_text())
        Draft7Validator.check_schema(schema)
        validators[path.name[: -len(".schema.json")]] = Draft7Validator(
            schema, format_checker=Draft7Validator.FORMAT_CHECKER
        )
    return validators


def text_examples():
    heading = ""
    lines = CIP_TEXT.read_text().split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
        if line.startswith("```json"):
            end = i + 1
            while not lines[end].startswith("```"):
                end += 1
            schema = next((s for h, s in TEXT_EXAMPLES.items() if h in heading), None)
            if schema:
                yield f"{CIP_TEXT.name}:{i + 1} ({heading})", schema, json.loads("\n".join(lines[i + 1 : end]))
            i = end
        i += 1


def main():
    validators = load_validators()
    failures = []
    checked = 0

    for kind in ("valid", "invalid"):
        for path in sorted((EXAMPLES / kind).glob("*/*.json")):
            schema = path.parent.name
            if schema not in validators:
                failures.append(f"{path.relative_to(ROOT)}: no schema named {schema}")
                continue
            errors = list(validators[schema].iter_errors(json.loads(path.read_text())))
            checked += 1
            if kind == "valid" and errors:
                failures.append(f"{path.relative_to(ROOT)}: expected valid, got: {errors[0].message}")
            if kind == "invalid" and not errors:
                failures.append(f"{path.relative_to(ROOT)}: expected invalid, but it passed")

    seen = set()
    for where, schema, doc in text_examples():
        seen.add(schema)
        checked += 1
        errors = list(validators[schema].iter_errors(doc))
        if errors:
            failures.append(f"{where}: example in the text is invalid: {errors[0].message}")
    for schema in set(TEXT_EXAMPLES.values()) - seen:
        failures.append(f"no example found in the text for schema {schema}")

    for schema in validators:
        for kind in ("valid", "invalid"):
            if not list((EXAMPLES / kind / schema).glob("*.json")):
                failures.append(f"schema {schema} has no {kind} examples")

    for f in failures:
        print("FAIL", f)
    print(f"{checked} checks, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
