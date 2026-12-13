"""AST-based architecture boundary tests enforcing core purity and pre-LLM scope."""

import ast
from pathlib import Path

import pytest

FORBIDDEN_CORE_IMPORTS = frozenset({"playwright", "typer", "jinja2", "sqlite3", "subprocess"})


@pytest.mark.unit
def test_core_modules_do_not_import_adapters() -> None:
    core_dir = Path("src/tracewise/core")
    py_files = sorted(core_dir.glob("*.py"))
    assert py_files, "Expected core Python modules"

    for path in py_files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])

        overlap = imported & FORBIDDEN_CORE_IMPORTS
        assert not overlap, f"{path} must not import adapter modules: {sorted(overlap)}"


@pytest.mark.unit
def test_no_premature_llm_placeholder_modules() -> None:
    pkg_root = Path("src/tracewise")
    assert not (pkg_root / "llm").exists()
    assert not (pkg_root / "intelligence").exists()
