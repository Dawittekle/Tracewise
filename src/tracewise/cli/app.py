"""Root Typer CLI application for Tracewise."""

import sys

import typer
import typer.rich_utils

from tracewise import __version__
from tracewise.cli.ai_cmd import ai_app
from tracewise.cli.console import (
    create_console_context,
    is_color_disabled_by_env,
    print_error,
    set_console_context,
)
from tracewise.cli.doctor_cmd import doctor_command
from tracewise.cli.init_cmd import init_command
from tracewise.cli.load_cmd import load_command
from tracewise.cli.replay_cmd import replay_command
from tracewise.cli.report_cmd import report_command
from tracewise.cli.runs_cmd import runs_app
from tracewise.cli.scan_cmd import scan_command
from tracewise.cli.scenario_cmd import scenario_app
from tracewise.cli.test_cmd import test_command
from tracewise.core.errors import TracewiseError
from tracewise.core.logging import configure_logging

app = typer.Typer(
    name="tracewise",
    help="Local-first web application testing CLI.",
    no_args_is_help=True,
    add_completion=False,
)

app.command(name="init")(init_command)
app.command(name="doctor")(doctor_command)
app.command(name="scan")(scan_command)
app.command(name="test")(test_command)
app.command(name="replay")(replay_command)
app.command(name="report")(report_command)
app.command(name="load")(load_command)
app.add_typer(scenario_app, name="scenario")
app.add_typer(runs_app, name="runs")
app.add_typer(ai_app, name="ai")


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"tracewise {__version__}")
        raise typer.Exit()


def _no_color_callback(value: bool) -> None:
    if value or is_color_disabled_by_env():
        typer.rich_utils.COLOR_SYSTEM = None
        typer.rich_utils.FORCE_TERMINAL = False


@app.callback()
def root_callback(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        help="Show the Tracewise version and exit.",
        callback=_version_callback,
        is_eager=True,
    ),
    verbose: bool = typer.Option(
        False,
        "--verbose",
        "-v",
        help="Enable debug logging.",
    ),
    quiet: bool = typer.Option(
        False,
        "--quiet",
        "-q",
        help="Show only errors.",
    ),
    no_color: bool = typer.Option(
        False,
        "--no-color",
        help="Disable ANSI color output.",
        callback=_no_color_callback,
        is_eager=True,
    ),
) -> None:
    """Tracewise CLI root options."""
    configure_logging(verbose=verbose, quiet=quiet)
    set_console_context(create_console_context(quiet=quiet, verbose=verbose, no_color=no_color))


def main() -> None:
    """CLI entry point handling structured Tracewise errors."""
    previous_color_system = typer.rich_utils.COLOR_SYSTEM
    previous_force_terminal = typer.rich_utils.FORCE_TERMINAL
    if is_color_disabled_by_env() or "--no-color" in sys.argv[1:]:
        typer.rich_utils.COLOR_SYSTEM = None
        typer.rich_utils.FORCE_TERMINAL = False
    try:
        app()
    except TracewiseError as exc:
        print_error(exc)
        sys.exit(exc.exit_code)
    finally:
        set_console_context(None)
        typer.rich_utils.COLOR_SYSTEM = previous_color_system
        typer.rich_utils.FORCE_TERMINAL = previous_force_terminal
