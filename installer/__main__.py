"""Entry point for `python3 -m installer`."""

import sys

from installer.cli import run_cli
from installer.ui import launch_gui


def main() -> None:
    """Handle CLI flags first, otherwise launch the GTK installer UI."""
    if run_cli():
        sys.exit(0)
    launch_gui()


if __name__ == "__main__":
    main()
