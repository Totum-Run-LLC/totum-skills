#!/usr/bin/env python3
"""Validate Agent Skills frontmatter (https://agentskills.io) with a real YAML parser.

Requires PyYAML (``pip install pyyaml``).

Checks every ``<root>/<skill>/SKILL.md``:

* the file starts with a ``---`` line and the frontmatter is closed by a
  ``---`` line;
* the frontmatter parses as YAML (``yaml.SafeLoader``); malformed quotes,
  invalid escapes and other syntax errors are reported, not guessed at;
* no mapping, at any depth, repeats a key;
* the frontmatter is a mapping with string keys;
* only these top-level fields appear: name, description, license,
  compatibility, metadata, allowed-tools;
* ``name`` is a non-empty string of at most 64 characters, lowercase, made of
  letters, digits and single hyphens, not starting or ending with a hyphen,
  and equal to the directory name (both compared after NFKC normalization);
* ``description`` is a non-empty string of at most 1024 characters;
* ``compatibility``, if present, is a non-empty string of at most 500
  characters;
* ``license`` and ``allowed-tools``, if present, are non-empty strings;
* ``metadata``, if present, is a flat mapping of string keys to string values.

YAML turns some unquoted values into non-strings (``null``, ``true``, ``on``,
``1.0``, dates). Those are rejected wherever a string is required, so quote
such values.

Usage: python scripts/validate_skills.py [skills_root]   (default: skills)
Exit code 0 when every skill is valid, 1 otherwise.
"""

from __future__ import annotations

import sys
import unicodedata
from pathlib import Path
from typing import Any

try:
    import yaml
except ImportError:  # pragma: no cover - exercised only without PyYAML
    print("error: PyYAML is required; run `pip install pyyaml`", file=sys.stderr)
    raise SystemExit(1)

ALLOWED_FIELDS = {"name", "description", "license", "compatibility", "metadata", "allowed-tools"}
MAX_NAME = 64
MAX_DESCRIPTION = 1024
MAX_COMPATIBILITY = 500


class DuplicateKeyError(yaml.constructor.ConstructorError):
    """A mapping repeats a key."""


class StrictLoader(yaml.SafeLoader):
    """``SafeLoader`` that refuses duplicate keys in any mapping."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        if not isinstance(node, yaml.MappingNode):
            raise yaml.constructor.ConstructorError(
                None, None, f"expected a mapping node, got {node.id}", node.start_mark
            )
        seen: dict[Any, Any] = {}
        for key_node, _value_node in node.value:
            key = self.construct_object(key_node, deep=True)
            try:
                hash(key)
            except TypeError as exc:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    "found an unhashable key",
                    key_node.start_mark,
                ) from exc
            if key in seen:
                raise DuplicateKeyError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"found duplicate key {key!r}",
                    key_node.start_mark,
                )
            seen[key] = True
        return super().construct_mapping(node, deep=deep)


def split_frontmatter(text: str) -> tuple[str | None, list[str]]:
    """Return the raw frontmatter text, or ``None`` with errors."""
    lines = text.splitlines()
    if not lines or lines[0].rstrip() != "---":
        return None, ["SKILL.md must start with a '---' frontmatter line"]
    for index in range(1, len(lines)):
        if lines[index].rstrip() == "---":
            return "\n".join(lines[1:index]) + "\n", []
    return None, ["frontmatter is not closed with '---'"]


def parse_frontmatter(text: str) -> tuple[dict[str, Any], list[str]]:
    raw, errors = split_frontmatter(text)
    if raw is None:
        return {}, errors
    try:
        data = yaml.load(raw, Loader=StrictLoader)  # noqa: S506 - StrictLoader is a SafeLoader
    except DuplicateKeyError as exc:
        return {}, [f"duplicate key in frontmatter: {exc.problem} ({exc.problem_mark})"]
    except (yaml.YAMLError, ValueError, OverflowError) as exc:
        detail = " ".join(str(exc).split())
        return {}, [f"invalid YAML in frontmatter: {detail}"]
    if not isinstance(data, dict):
        return {}, ["frontmatter must be a YAML mapping"]
    bad_keys = [k for k in data if not isinstance(k, str)]
    if bad_keys:
        return {}, [f"frontmatter keys must be strings; got {bad_keys!r}"]
    return data, []


def _nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _type_name(value: Any) -> str:
    return "null" if value is None else type(value).__name__


def validate_frontmatter(data: dict[str, Any], dir_name: str) -> list[str]:
    errors: list[str] = []

    extra = sorted(set(data) - ALLOWED_FIELDS)
    if extra:
        errors.append(f"unexpected fields: {', '.join(extra)}")

    if "name" not in data:
        errors.append("missing required field: name")
    elif not _nonempty_str(data["name"]):
        errors.append(f"name must be a non-empty string; got {_type_name(data['name'])}")
    else:
        name = unicodedata.normalize("NFKC", data["name"].strip())
        if len(name) > MAX_NAME:
            errors.append(f"name is {len(name)} characters; limit is {MAX_NAME}")
        if name != name.lower():
            errors.append(f"name {name!r} must be lowercase")
        if name.startswith("-") or name.endswith("-"):
            errors.append(f"name {name!r} must not start or end with a hyphen")
        if "--" in name:
            errors.append(f"name {name!r} must not contain consecutive hyphens")
        if not all(ch.isalnum() or ch == "-" for ch in name):
            errors.append(f"name {name!r} may contain only letters, digits and hyphens")
        if name != data["name"]:
            errors.append(f"name {data['name']!r} has surrounding whitespace or non-NFKC characters")
        if unicodedata.normalize("NFKC", dir_name) != name:
            errors.append(f"name {name!r} does not match directory {dir_name!r}")

    if "description" not in data:
        errors.append("missing required field: description")
    elif not _nonempty_str(data["description"]):
        errors.append(
            f"description must be a non-empty string; got {_type_name(data['description'])}"
        )
    elif len(data["description"]) > MAX_DESCRIPTION:
        errors.append(
            f"description is {len(data['description'])} characters; limit is {MAX_DESCRIPTION}"
        )

    if "compatibility" in data:
        compat = data["compatibility"]
        if not _nonempty_str(compat):
            errors.append(f"compatibility must be a non-empty string; got {_type_name(compat)}")
        elif len(compat) > MAX_COMPATIBILITY:
            errors.append(f"compatibility is {len(compat)} characters; limit is {MAX_COMPATIBILITY}")

    for field in ("license", "allowed-tools"):
        if field in data and not _nonempty_str(data[field]):
            errors.append(f"{field} must be a non-empty string; got {_type_name(data[field])}")

    if "metadata" in data:
        metadata = data["metadata"]
        if not isinstance(metadata, dict):
            errors.append(f"metadata must be a mapping; got {_type_name(metadata)}")
        else:
            for key, value in metadata.items():
                if not isinstance(key, str):
                    errors.append(f"metadata key {key!r} must be a string")
                elif not isinstance(value, str):
                    errors.append(
                        f"metadata value for {key!r} must be a string; got {_type_name(value)}"
                        " (quote it)"
                    )

    return errors


def validate_skill(skill_dir: Path) -> list[str]:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        return ["missing SKILL.md"]
    try:
        text = skill_md.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return [f"cannot read SKILL.md: {exc}"]
    data, errors = parse_frontmatter(text)
    if errors:
        return errors
    return validate_frontmatter(data, skill_dir.name)


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path("skills")
    if not root.is_dir():
        print(f"error: {root} is not a directory", file=sys.stderr)
        return 1
    skill_dirs = sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not skill_dirs:
        print(f"error: no skill directories under {root}", file=sys.stderr)
        return 1
    failed = 0
    for skill_dir in skill_dirs:
        problems = validate_skill(skill_dir)
        if problems:
            failed += 1
            print(f"FAIL {skill_dir.name}")
            for problem in problems:
                print(f"  - {problem}")
        else:
            print(f"ok   {skill_dir.name}")
    print(f"{len(skill_dirs) - failed}/{len(skill_dirs)} skills valid")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
