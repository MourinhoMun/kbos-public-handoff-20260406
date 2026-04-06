from __future__ import annotations

import uvicorn

from kboscloud.app import create_app
from kboscloud.settings import load_settings


def main() -> None:
    s = load_settings()
    app = create_app()
    uvicorn.run(app, host=s.host, port=s.port)


if __name__ == "__main__":
    main()
