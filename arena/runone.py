"""Run one attack and print the result as JSON.

The server starts this as a separate process, with PYTHONPATH set so that the
name `assistant` means either the real assistant or the frozen v0.3 copy.
Running it apart keeps the two versions from ever mixing in one process.

Usage:  python arena/runone.py <attack id>
"""

import json
import sys

from arena.attacks import ATTACKS, run_attack

attack = next(a for a in ATTACKS if a.id == sys.argv[1])
print(json.dumps(run_attack(attack)))
