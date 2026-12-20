"""Entry point of the frozen (PyInstaller) build."""
import sys

from kingdomwindows.app import main

if __name__ == "__main__":
    sys.exit(main())
