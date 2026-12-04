from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("validate_skills", ROOT / "scripts" / "validate_skills.py")
assert _spec is not None and _spec.loader is not None
vs = importlib.util.module_from_spec(_spec)
sys.modules["validate_skills"] = vs
_spec.loader.exec_module(vs)

VALID = """---
name: demo-skill
description: "Does a thing. Use when the thing needs doing."
license: MIT
compatibility: "Requires Python 3.9+."
metadata:
  author: Example Org
  version: "0.1.0"
---

# Demo
"""


def make_skill(tmp_path: Path, text: str, name: str = "demo-skill") -> Path:
    skill_dir = tmp_path / name
    skill_dir.mkdir()
    (skill_dir / "SKILL.md").write_text(text, encoding="utf-8")
    return skill_dir


def errors_for(tmp_path: Path, text: str, name: str = "demo-skill") -> list[str]:
    return vs.validate_skill(make_skill(tmp_path, text, name))


def test_valid_skill(tmp_path):
    assert errors_for(tmp_path, VALID) == []


def test_repository_skills_are_valid():
    skill_dirs = sorted(p for p in (ROOT / "skills").iterdir() if p.is_dir())
    assert skill_dirs
    for skill_dir in skill_dirs:
        assert vs.validate_skill(skill_dir) == [], skill_dir.name


@pytest.mark.parametrize("value", ["null", "~", "", "true", "1.5", "2026-01-01", "[a, b]", "{a: b}"])
def test_description_must_be_a_string(tmp_path, value):
    text = VALID.replace(
        'description: "Does a thing. Use when the thing needs doing."', f"description: {value}"
    )
    errors = errors_for(tmp_path, text)
    assert any("description must be a non-empty string" in e for e in errors), errors


def test_blank_quoted_description_rejected(tmp_path):
    text = VALID.replace(
        'description: "Does a thing. Use when the thing needs doing."', 'description: "   "'
    )
    assert any("description must be a non-empty string" in e for e in errors_for(tmp_path, text))


def test_duplicate_metadata_key_rejected(tmp_path):
    text = VALID.replace("  author: Example Org\n", "  author: Example Org\n  author: Someone Else\n")
    errors = errors_for(tmp_path, text)
    assert len(errors) == 1 and "duplicate key" in errors[0] and "author" in errors[0], errors


def test_duplicate_top_level_key_rejected(tmp_path):
    text = VALID.replace("license: MIT\n", "license: MIT\nlicense: Apache-2.0\n")
    errors = errors_for(tmp_path, text)
    assert len(errors) == 1 and "duplicate key" in errors[0], errors


@pytest.mark.parametrize(
    "line",
    [
        'description: "unterminated',
        "description: 'unterminated",
        'description: "bad escape \\q here"',
        'description: "inner "quote" here"',
        "description: a: b",
    ],
)
def test_malformed_quotes_and_syntax_rejected(tmp_path, line):
    text = VALID.replace('description: "Does a thing. Use when the thing needs doing."', line)
    errors = errors_for(tmp_path, text)
    assert len(errors) == 1 and errors[0].startswith("invalid YAML"), errors


def test_oversized_fields_rejected(tmp_path):
    long_name = "a" * 65
    text = (
        VALID.replace("name: demo-skill", f"name: {long_name}")
        .replace(
            'description: "Does a thing. Use when the thing needs doing."',
            f'description: "{"d" * 1025}"',
        )
        .replace('compatibility: "Requires Python 3.9+."', f'compatibility: "{"c" * 501}"')
    )
    errors = errors_for(tmp_path, text, name=long_name)
    assert any("name is 65 characters" in e for e in errors), errors
    assert any("description is 1025 characters" in e for e in errors), errors
    assert any("compatibility is 501 characters" in e for e in errors), errors


def test_limits_are_inclusive(tmp_path):
    name = "a" * 64
    text = VALID.replace("name: demo-skill", f"name: {name}").replace(
        'description: "Does a thing. Use when the thing needs doing."',
        f'description: "{"d" * 1024}"',
    )
    assert errors_for(tmp_path, text, name=name) == []


@pytest.mark.parametrize(
    "name,fragment",
    [
        ("Demo-Skill", "lowercase"),
        ("-demo", "hyphen"),
        ("demo-", "hyphen"),
        ("demo--skill", "consecutive"),
        ("demo_skill", "letters, digits and hyphens"),
    ],
)
def test_bad_names_rejected(tmp_path, name, fragment):
    text = VALID.replace("name: demo-skill", f"name: {name}")
    errors = errors_for(tmp_path, text, name=name)
    assert any(fragment in e for e in errors), errors


def test_name_must_match_directory(tmp_path):
    errors = errors_for(tmp_path, VALID, name="other-dir")
    assert any("does not match directory" in e for e in errors), errors


def test_unexpected_field_rejected(tmp_path):
    text = VALID.replace("license: MIT\n", "license: MIT\nversion: 1\n")
    assert any("unexpected fields: version" in e for e in errors_for(tmp_path, text))


@pytest.mark.parametrize("value", ["1.0", "true", "null", "[1, 2]", "{a: b}"])
def test_metadata_values_must_be_strings(tmp_path, value):
    text = VALID.replace('  version: "0.1.0"', f"  version: {value}")
    errors = errors_for(tmp_path, text)
    assert any("metadata value for 'version' must be a string" in e for e in errors), errors


def test_metadata_must_be_mapping(tmp_path):
    text = VALID.replace('metadata:\n  author: Example Org\n  version: "0.1.0"\n', "metadata: flat\n")
    assert any("metadata must be a mapping" in e for e in errors_for(tmp_path, text))


@pytest.mark.parametrize("field,value", [("license", "null"), ("compatibility", "~"), ("allowed-tools", "42")])
def test_optional_string_fields_reject_non_strings(tmp_path, field, value):
    text = VALID.replace("license: MIT\n", f"license: MIT\n{field}: {value}\n" if field != "license" else f"license: {value}\n")
    if field == "compatibility":
        text = text.replace('compatibility: "Requires Python 3.9+."\n', "")
    errors = errors_for(tmp_path, text)
    assert any(f"{field} must be a non-empty string" in e for e in errors), errors


def test_missing_or_unclosed_frontmatter(tmp_path):
    assert errors_for(tmp_path, "# no frontmatter\n") == [
        "SKILL.md must start with a '---' frontmatter line"
    ]
    other = tmp_path / "second"
    other.mkdir()
    assert errors_for(other, "---\nname: demo-skill\n") == ["frontmatter is not closed with '---'"]


def test_non_mapping_frontmatter(tmp_path):
    assert errors_for(tmp_path, "---\n- a\n- b\n---\n") == ["frontmatter must be a YAML mapping"]


def test_missing_required_fields(tmp_path):
    errors = errors_for(tmp_path, "---\nlicense: MIT\n---\n")
    assert "missing required field: name" in errors
    assert "missing required field: description" in errors


def test_unsafe_tags_rejected(tmp_path):
    text = VALID.replace(
        'description: "Does a thing. Use when the thing needs doing."',
        "description: !!python/object/apply:os.system ['true']",
    )
    errors = errors_for(tmp_path, text)
    assert len(errors) == 1 and errors[0].startswith("invalid YAML"), errors


def test_main_exit_codes(tmp_path, capsys):
    good = tmp_path / "good"
    good.mkdir()
    make_skill(good, VALID)
    assert vs.main(["validate_skills.py", str(good)]) == 0
    bad = tmp_path / "bad"
    bad.mkdir()
    make_skill(bad, VALID.replace("license: MIT\n", "license: MIT\nlicense: MIT\n"))
    assert vs.main(["validate_skills.py", str(bad)]) == 1
    assert "FAIL demo-skill" in capsys.readouterr().out


def test_malformed_date_scalar_is_reported_not_raised(tmp_path):
    text = VALID.replace(
        'description: "Does a thing. Use when the thing needs doing."',
        "description: 2026-02-30",
    )
    errors = errors_for(tmp_path, text)
    assert len(errors) == 1 and errors[0].startswith("invalid YAML"), errors


def test_main_continues_after_malformed_date_scalar(tmp_path, capsys):
    root = tmp_path / "skills"
    root.mkdir()
    bad_text = VALID.replace("name: demo-skill", "name: a-bad").replace(
        'description: "Does a thing. Use when the thing needs doing."',
        "description: 2026-02-30",
    )
    good_text = VALID.replace("name: demo-skill", "name: b-good")
    make_skill(root, bad_text, name="a-bad")
    make_skill(root, good_text, name="b-good")
    assert vs.main(["validate_skills.py", str(root)]) == 1
    out = capsys.readouterr().out
    assert "FAIL a-bad" in out
    assert "ok   b-good" in out
    assert "1/2 skills valid" in out
