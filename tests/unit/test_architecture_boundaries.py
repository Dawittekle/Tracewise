"""AST-based architecture boundary tests enforcing core purity and pre-LLM scope."""

import ast
from pathlib import Path

import pytest

FORBIDDEN_CORE_IMPORTS = frozenset(
    {
        "playwright",
        "typer",
        "jinja2",
        "sqlite3",
        "subprocess",
        "rich",
        "openai",
        "anthropic",
        "google",
        "keyring",
        "httpx",
        "litellm",
    }
)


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
    assert (pkg_root / "llm").is_dir()
    assert (pkg_root / "credentials").is_dir()
    assert (pkg_root / "planning").is_dir()
    assert not (pkg_root / "intelligence").exists()


@pytest.mark.unit
def test_non_ai_modules_do_not_import_ai_sdks_or_keyring() -> None:
    forbidden_roots = frozenset({"openai", "anthropic", "google", "keyring", "litellm"})
    non_ai_dirs = (
        "core",
        "browser",
        "discovery",
        "orchestration",
        "performance",
        "analysis",
        "storage",
        "reporting",
    )
    pkg_root = Path("src/tracewise")
    files_to_check: list[Path] = []
    for subdir in non_ai_dirs:
        files_to_check.extend(sorted((pkg_root / subdir).rglob("*.py")))
    for cli_file in sorted((pkg_root / "cli").glob("*.py")):
        if cli_file.name not in {"ai_cmd.py", "app.py"}:
            files_to_check.append(cli_file)

    for path in files_to_check:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    assert top not in forbidden_roots, f"{path} must not import {top}"
                    assert not alias.name.startswith("tracewise.llm"), (
                        f"{path} must not import tracewise.llm"
                    )
                    assert not alias.name.startswith("tracewise.planning"), (
                        f"{path} must not import tracewise.planning"
                    )
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                assert top not in forbidden_roots, f"{path} must not import {top}"
                assert not node.module.startswith("tracewise.llm"), (
                    f"{path} must not import tracewise.llm"
                )
                assert not node.module.startswith("tracewise.planning"), (
                    f"{path} must not import tracewise.planning"
                )
