#!/usr/bin/env python3
"""Portable entrypoint; no installation or editable package needed."""
from outlook_assistant.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
