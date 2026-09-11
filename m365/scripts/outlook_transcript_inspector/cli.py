#!/usr/bin/env python3
import sys
import argparse

def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("url", help="Outlook event URL")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    from .inspector import run
    print(run(args.url, args.timeout))

if __name__ == "__main__":
    main()
