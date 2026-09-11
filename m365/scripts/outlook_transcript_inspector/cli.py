#!/usr/bin/env python3
import sys
import argparse
import traceback

def main(argv=None):
    parser = argparse.ArgumentParser(description="Outlook transcript stream URL inspector")
    parser.add_argument("url", help="Outlook event URL (outlook_url)")
    parser.add_argument("--timeout", type=int, default=30, help="Capture timeout in seconds")
    args = parser.parse_args(argv)

    from .inspector import run, NoTranscriptButtonError
    try:
        result_url = run(args.url, args.timeout)
        print(result_url)
        return 0
    except NoTranscriptButtonError as e:
        print(str(e), file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Capture failed: {e}", file=sys.stderr)
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
