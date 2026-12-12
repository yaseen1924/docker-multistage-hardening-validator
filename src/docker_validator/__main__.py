"""Module entrypoint for `python -m docker_validator`."""

import sys

from docker_validator.cli import main

if __name__ == "__main__":
    sys.exit(main())
