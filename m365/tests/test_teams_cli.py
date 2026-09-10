#!/usr/bin/env python3
import importlib.util
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

# Basic import test
import teams_cli

def test_load_token_exists():
    assert callable(teams_cli.load_token)


def test_import():
    assert hasattr(teams_cli, "main")
    assert hasattr(teams_cli, "load_token")
