"""``python -m portfolio_agent``, the same entry point as the ``bpa`` command.

Both go through ``cli.main`` so they cannot report different versions or
accept different arguments (M0-REQ-01b).
"""

from __future__ import annotations

import sys

from portfolio_agent.cli import main

if __name__ == "__main__":
    sys.exit(main())
