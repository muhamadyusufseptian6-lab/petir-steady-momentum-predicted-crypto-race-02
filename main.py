"""Sandbox entrypoint: copy PREDICTED.json into the output directory.

The output directory is MAKEFUN_OUTPUT_DIR when set, else /output.  Nothing
else is written; the live bot (bot.py) runs outside the sandbox.
"""

import os
import shutil
import sys


def main() -> int:
    root = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(root, "PREDICTED.json")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(output_dir, exist_ok=True)
    shutil.copyfile(source, os.path.join(output_dir, "PREDICTED.json"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
