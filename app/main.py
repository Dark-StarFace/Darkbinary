from __future__ import annotations

import sys
from pathlib import Path


def _ensure_path() -> None:
    root = Path(__file__).resolve().parent.parent
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))


def main() -> None:
    _ensure_path()
    from app.ui.main_window import DualLinkApp

    app = DualLinkApp()
    app.mainloop()


if __name__ == "__main__":
    main()
