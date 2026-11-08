"""Command-line interface for the Antigravity Automation Controller."""

import argparse
import asyncio
import json
import sys
try:
    from .config import ControllerConfig
    from .controller import AutomationController
except ImportError:
    from config import ControllerConfig
    from controller import AutomationController


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Antigravity SDK Automation Controller CLI",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "task",
        nargs="?",
        default=None,
        help="Automation task prompt to execute",
    )
    parser.add_argument(
        "-i",
        "--interactive",
        action="store_true",
        help="Start interactive prompt loop",
    )
    parser.add_argument(
        "-H",
        "--health",
        "-Health",
        action="store_true",
        dest="health",
        help="Run health check and print configuration diagnostics",
    )
    parser.add_argument(
        "-Interactive",
        action="store_true",
        dest="interactive",
        help=argparse.SUPPRESS,
    )
    parser.add_argument(
        "--provider",
        choices=["gemini", "local"],
        default=None,
        help="Backend provider (gemini or local)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model identifier",
    )
    parser.add_argument(
        "--mode",
        choices=["autonomous", "safe"],
        default=None,
        help="Execution mode (autonomous enables automatic tool/shell execution)",
    )
    return parser.parse_args()


async def main_async() -> int:
    args = parse_args()
    config = ControllerConfig.from_env()

    if args.provider:
        config.provider = args.provider
    if args.model:
        if config.provider == "local":
            config.local_model = args.model
        else:
            config.model = args.model
    if args.mode:
        config.mode = args.mode

    controller = AutomationController(config)

    if args.health:
        info = controller.health_check()
        print(json.dumps(info, indent=2))
        return 0

    if args.interactive or not args.task:
        await controller.run_interactive()
        return 0

    # One-shot task execution
    print(f"Executing task: {args.task}")
    try:
        result = await controller.execute_task(args.task)
        print("\n=== Result ===")
        print(result)
        return 0
    except Exception as exc:
        print(f"\n[Error executing task]: {exc}", file=sys.stderr)
        return 1


def main():
    sys.exit(asyncio.run(main_async()))


if __name__ == "__main__":
    main()
