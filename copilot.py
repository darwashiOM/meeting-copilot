#!/usr/bin/env python3
"""Run with: python copilot.py --project <folder>"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mc.cli import main

if __name__ == "__main__":
    sys.exit(main())
