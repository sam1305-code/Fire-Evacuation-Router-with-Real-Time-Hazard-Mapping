"""Command-line interface for deterministic public-API simulation."""

import argparse
import asyncio
import json
from pathlib import Path

from simulator.client import BackendClient, SimulatorClientError
from simulator.engine import SimulatorEngine
from simulator.scenarios import SCENARIO_TYPES
from simulator.simulator import FireEvacuationSimulator

DEFAULT_CONTROL_PATH = Path(".simulator-control.json")


class ControlFile:
    """Small cross-process control channel for one local simulator process."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def write(self, command: str) -> None:
        """Atomically publish a pause, run, or reset command."""

        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps({"command": command}), encoding="utf-8")
        temporary.replace(self.path)

    def consume(self) -> str:
        """Read current control state and consume one-shot reset commands."""

        if not self.path.exists():
            return "run"
        try:
            command = str(json.loads(self.path.read_text(encoding="utf-8"))["command"])
        except (OSError, KeyError, TypeError, json.JSONDecodeError):
            return "run"
        if command == "reset":
            self.write("run")
        return command if command in {"run", "pause", "reset"} else "run"


def build_parser() -> argparse.ArgumentParser:
    """Build the documented command parser."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--control-file",
        type=Path,
        default=DEFAULT_CONTROL_PATH,
        help=argparse.SUPPRESS,
    )
    subcommands = parser.add_subparsers(dest="command", required=True)
    subcommands.add_parser("list", help="List deterministic scenarios.")
    run = subcommands.add_parser("run", help="Run a scenario continuously.")
    run.add_argument("scenario", choices=sorted(SCENARIO_TYPES))
    run.add_argument("--seed", type=int, default=1)
    run.add_argument("--backend-url", default="http://127.0.0.1:8000")
    run.add_argument("--tick-rate", type=float, default=1.0)
    run.add_argument("--speed", type=float, choices=(1.0, 2.0, 5.0, 10.0), default=1.0)
    run.add_argument(
        "--ticks",
        type=int,
        default=None,
        help="Stop after N ticks; default runs continuously.",
    )
    for command in ("pause", "resume", "reset"):
        control = subcommands.add_parser(
            command, help=f"{command.title()} the local simulator."
        )
        if command == "reset":
            control.add_argument("--backend-url", default="http://127.0.0.1:8000")
    return parser


async def _run(args: argparse.Namespace, control: ControlFile) -> None:
    """Discover the facility and drive a selected scenario."""

    control.write("run")
    async with BackendClient(args.backend_url) as client:
        facility = await client.facility()
        simulator = FireEvacuationSimulator(
            facility,
            args.scenario,
            seed=args.seed,
            tick_duration_ms=round(args.tick_rate * 1000),
        )

        async def report(tick: int, accepted: int) -> None:
            print(f"tick={tick} accepted={accepted} scenario={args.scenario}")

        engine = SimulatorEngine(
            simulator,
            client,
            tick_rate_seconds=args.tick_rate,
            speed_multiplier=args.speed,
            observer=report,
            control_reader=control.consume,
        )
        await engine.run(maximum_ticks=args.ticks)


async def _reset_backend(url: str) -> None:
    """Reset backend runtime state through the public API."""

    async with BackendClient(url) as client:
        await client.reset()


def main(argv: list[str] | None = None) -> int:
    """Execute one simulator CLI command and return a process exit status."""

    args = build_parser().parse_args(argv)
    control = ControlFile(args.control_file)
    if args.command == "list":
        for name, scenario_type in sorted(SCENARIO_TYPES.items()):
            print(f"{name}: {scenario_type.description}")
        return 0
    if args.command == "pause":
        control.write("pause")
        print("Simulator pause requested.")
        return 0
    if args.command == "resume":
        control.write("run")
        print("Simulator resume requested.")
        return 0
    try:
        if args.command == "reset":
            control.write("reset")
            asyncio.run(_reset_backend(args.backend_url))
            print("Simulator and backend reset requested.")
        else:
            asyncio.run(_run(args, control))
    except (SimulatorClientError, KeyboardInterrupt) as error:
        if isinstance(error, SimulatorClientError):
            print(f"Simulator stopped: {error}")
            return 1
        print("Simulator stopped by user.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
