"""Measure the machine running this Python process."""
from datetime import datetime, timezone
from pathlib import Path
import psutil


def collect_metrics():
    cpu = psutil.cpu_percent(interval=0.5)
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cpu_pct": cpu,
        "mem_pct": psutil.virtual_memory().percent,
        "disk_pct": psutil.disk_usage(str(Path.home())).percent,
    }


if __name__ == "__main__":
    import json
    print(json.dumps(collect_metrics(), indent=2))
