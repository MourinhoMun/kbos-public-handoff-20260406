#!/usr/bin/env python3
"""PyInstaller entrypoint.

Keep this as a tiny wrapper so PyInstaller has a stable script path.
"""

from kboscli.main import app


def main() -> None:
    app()


if __name__ == "__main__":
    main()
