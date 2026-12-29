"""Where things live. Everything can be moved with environment variables; nothing here depends on one machine."""
import os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
STATE = Path(os.environ.get('VIOUR_STATE', ROOT/'state'))
LOGS = Path(os.environ.get('VIOUR_LOGS', ROOT/'logs'))
CONFIG = Path(os.environ.get('VIOUR_CONFIG', ROOT/'config'))
BUILD = Path(os.environ.get('VIOUR_BUILD', ROOT/'build'))
for p in (STATE, LOGS): p.mkdir(parents=True, exist_ok=True)
