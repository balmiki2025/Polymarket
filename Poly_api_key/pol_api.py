from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from polymarket_bot.tools.polymarket_creds import main


if __name__ == "__main__":
    raise SystemExit(main())
