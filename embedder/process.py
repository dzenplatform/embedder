from __future__ import annotations

import os
from pathlib import Path
import subprocess


def rss_bytes() -> int | None:
    """Return the current resident memory of this process, when available."""

    statm = Path("/proc/self/statm")
    if statm.exists():
        try:
            resident_pages = int(statm.read_text(encoding="ascii").split()[1])
            return resident_pages * os.sysconf("SC_PAGE_SIZE")
        except (IndexError, OSError, ValueError):
            pass
    try:
        output = subprocess.check_output(
            ["ps", "-o", "rss=", "-p", str(os.getpid())], text=True, timeout=1
        )
        return int(output.strip()) * 1024
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
