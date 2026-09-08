#!/usr/bin/env python3
"""
Search an Outlook/M365 mailbox by subject keyword via Microsoft Graph, and
return each match's Outlook web link (the URL that opens the message in
Outlook on the web).

This script does NOT perform any login itself. It expects a valid
Microsoft Graph access token (scope: Mail.Read or Mail.ReadWrite) to
already exist, obtained separately (e.g. via the companion
m365-device-login skill). Pass the token in with --access-token, or point
--token-file at any JSON file containing an "access_token" field (this
includes the last_login_result.json produced by the m365-device-login
skill), or set the GRAPH_ACCESS_TOKEN environment variable.

Uses only the Python standard library (urllib) -- no extra packages to
install.

Subcommands:
  list-folders   List the mailbox's folders (inbox, sent items, custom
                 folders, etc.) with their Graph folder IDs -- useful when
                 the user wants to search a custom folder that isn't one
                 of the well-known ones.
  search         Search one or more folders' subjects for a keyword and
                 return matches with their webLink.

Usage:
  # See what folders exist (including custom ones)
  python3 search_email.py --token-file /path/to/last_login_result.json list-folders

  # Search the inbox
  python3 search_email.py --token-file /path/to/last_login_result.json search \\
      --keyword "invoice" --folder inbox

  # Search across inbox AND sent items
  python3 search_email.py --token-file /path/to/last_login_result.json search \\
      --keyword "quarterly report" --folder inbox,sent

  # Search the entire mailbox
  python3 search_email.py --token-file /path/to/last_login_result.json search \\
      --keyword "invoice" --folder all

  # Search a custom folder by its Graph folder ID (from list-folders)
  python3 search_email.py --token-file /path/to/last_login_result.json search \\
      --keyword "invoice" --folder-id AAMkAGI1AAAoQpVpAAA=

Exit codes:
  0 = success (see printed JSON / last_search_result.json)
  1 = Graph API error
  2 = bad invocation (missing/invalid args)
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
GRAPH_BASE = "https://graph.microsoft.com/v1.0"

# Well-known folder names Graph recognizes directly, keyed by the friendly
# aliases we accept on the command line.
WELL_KNOWN_FOLDERS = {
    "inbox": "inbox",
    "sent": "sentitems",
    "sentitems": "sentitems",
    "drafts": "drafts",
    "deleted": "deleteditems",
    "deleteditems": "deleteditems",
    "archive": "archive",
    "junk": "junkemail",
    "junkemail": "junkemail",
    "outbox": "outbox",
}


def eprint(*args, **kwargs):
    print(*args, file=sys.stderr, **kwargs)


def write_result(path, data):
    tmp_path = path + ".tmp"
    with open(tmp_path, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp_path, path)


def resolve_access_token(args):
    if args.access_token:
        return args.access_token
    if args.token_file:
        try:
            with open(args.token_file) as f:
                data = json.load(f)
        except Exception as e:
            eprint(f"ERROR: could not read --token-file {args.token_file}: {e}")
            sys.exit(2)
        token = data.get("access_token")
        if not token:
            eprint(f"ERROR: no 'access_token' field found in {args.token_file}.")
            sys.exit(2)
        return token
    env_token = os.environ.get("GRAPH_ACCESS_TOKEN")
    if env_token:
        return env_token
    eprint("ERROR: no access token provided. Use --access-token, --token-file, "
           "or set GRAPH_ACCESS_TOKEN. Obtain one first via the m365-device-login skill.")
    sys.exit(2)


def graph_get(url, access_token, extra_headers=None):
    req = urllib.request.Request(url, method="GET")
    req.add_header("Authorization", f"Bearer {access_token}")
    for k, v in (extra_headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            status = resp.status
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        status = e.code
        raw = e.read().decode("utf-8", errors="replace")
    except urllib.error.URLError as e:
        eprint(f"ERROR: could not reach {url}: {e.reason}")
        eprint("Check network connectivity to graph.microsoft.com (proxy/firewall rules, DNS).")
        sys.exit(1)
    try:
        parsed = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        parsed = None
    return status, parsed, raw


def paged_get(url, access_token, extra_headers=None, cap=200):
    """Follow @odata.nextLink until exhausted or `cap` items collected."""
    items = []
    next_url = url
    while next_url and len(items) < cap:
        status, parsed, raw = graph_get(next_url, access_token, extra_headers=extra_headers)
        if status != 200 or parsed is None:
            return status, items, parsed if parsed is not None else raw
        items.extend(parsed.get("value", []))
        next_url = parsed.get("@odata.nextLink")
    return 200, items[:cap], None


def cmd_list_folders(args):
    access_token = resolve_access_token(args)
    params = urllib.parse.urlencode({"$top": str(args.top), "$select": "id,displayName,parentFolderId"})
    url = f"{GRAPH_BASE}/{args.user}/mailFolders?{params}"
    status, items, err = paged_get(url, access_token, cap=args.top)
    result = {"action": "list-folders", "http_status": status}
    if status == 200:
        result["status_ok"] = True
        result["folders"] = [
            {"id": f["id"], "displayName": f.get("displayName"), "parentFolderId": f.get("parentFolderId")}
            for f in items
        ]
        result["note"] = ("Only top-level folders are listed. If the user's target folder is a "
                           "subfolder of one shown here, ask Graph for its children via "
                           "GET /mailFolders/{id}/childFolders, or ask the user for more detail.")
    else:
        result["status_ok"] = False
        result["response"] = err
    write_result(os.path.join(SCRIPT_DIR, "last_search_result.json"), result)
    print(json.dumps(result, indent=2))
    return 0 if result["status_ok"] else 1


def resolve_search_targets(args):
    """Return a list of (label, endpoint_path) tuples to search."""
    targets = []
    if args.folder:
        names = [n.strip().lower() for n in args.folder.split(",") if n.strip()]
        if "all" in names:
            return [("all mail", f"/{args.user}/messages")]
        for n in names:
            if n not in WELL_KNOWN_FOLDERS:
                eprint(f"ERROR: unrecognized --folder value '{n}'. Known: "
                       f"{', '.join(sorted(set(WELL_KNOWN_FOLDERS) | {'all'}))}. "
                       f"For a custom folder, use --folder-id instead (see list-folders).")
                sys.exit(2)
            wk = WELL_KNOWN_FOLDERS[n]
            targets.append((n, f"/{args.user}/mailFolders/{wk}/messages"))
    if args.folder_id:
        for fid in [f.strip() for f in args.folder_id.split(",") if f.strip()]:
            targets.append((fid, f"/{args.user}/mailFolders/{fid}/messages"))
    if not targets:
        eprint("ERROR: specify --folder (e.g. inbox, sent, drafts, deleted, archive, junk, "
               "outbox, all, or a comma-separated combination) and/or --folder-id.")
        sys.exit(2)
    return targets


def cmd_search(args):
    access_token = resolve_access_token(args)
    targets = resolve_search_targets(args)

    all_results = []
    for label, path in targets:
        search_value = f'"subject:{args.keyword}"'
        params = urllib.parse.urlencode({
            "$search": search_value,
            "$select": "subject,receivedDateTime,from,webLink,id,parentFolderId",
            "$top": "25",
        })
        url = f"{GRAPH_BASE}{path}?{params}"
        status, items, err = paged_get(
            url, access_token,
            extra_headers={"ConsistencyLevel": "eventual"},
            cap=args.max_results,
        )
        if status != 200:
            result = {"action": "search", "http_status": status, "status_ok": False,
                      "folder_attempted": label, "response": err}
            write_result(os.path.join(SCRIPT_DIR, "last_search_result.json"), result)
            print(json.dumps(result, indent=2))
            return 1
        for msg in items:
            sender = None
            f = msg.get("from", {}).get("emailAddress") if msg.get("from") else None
            if f:
                sender = f.get("name") or f.get("address")
            all_results.append({
                "subject": msg.get("subject"),
                "receivedDateTime": msg.get("receivedDateTime"),
                "from": sender,
                "webLink": msg.get("webLink"),
                "id": msg.get("id"),
                "folder": label,
            })

    # Merge results from multiple folders in a stable, predictable order
    # (most recent first) rather than leaving them grouped by folder.
    all_results.sort(key=lambda m: m.get("receivedDateTime") or "", reverse=True)
    truncated = len(all_results) > args.max_results
    all_results = all_results[:args.max_results]
    for i, m in enumerate(all_results, start=1):
        m["index"] = i

    result = {
        "action": "search",
        "status_ok": True,
        "keyword": args.keyword,
        "folders_searched": [label for label, _ in targets],
        "count": len(all_results),
        "truncated": truncated,
        "results": all_results,
    }
    write_result(os.path.join(SCRIPT_DIR, "last_search_result.json"), result)
    print(json.dumps(result, indent=2))
    return 0


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--access-token", help="Graph access token. Also read from GRAPH_ACCESS_TOKEN.")
    p.add_argument("--token-file",
                   help="Path to a JSON file containing an 'access_token' field "
                        "(e.g. the m365-device-login skill's last_login_result.json).")
    p.add_argument("--user", default="me",
                   help="Whose mailbox to search: 'me' (default) or a specific UPN/email/"
                        "object-id for a shared mailbox you have delegated access to.")

    sub = p.add_subparsers(dest="command", required=True)

    lf = sub.add_parser("list-folders", help="List mailbox folders (including custom ones) with their IDs.")
    lf.add_argument("--top", type=int, default=100, help="Max folders to return. Default: 100.")

    s = sub.add_parser("search", help="Search subjects for a keyword and return matches with webLink.")
    s.add_argument("--keyword", required=True, help="Keyword/phrase to look for in the email subject.")
    s.add_argument("--folder",
                   help="Comma-separated well-known folder(s) to search: inbox, sent, drafts, "
                        "deleted, archive, junk, outbox, or 'all' for the whole mailbox. "
                        "Combine with --folder-id for custom folders.")
    s.add_argument("--folder-id",
                   help="Comma-separated Graph folder ID(s) for custom folders (from list-folders).")
    s.add_argument("--max-results", type=int, default=50,
                   help="Cap on total results returned across all searched folders. Default: 50.")

    return p.parse_args()


def main():
    args = parse_args()
    if args.command == "list-folders":
        return cmd_list_folders(args)
    elif args.command == "search":
        return cmd_search(args)
    return 2


if __name__ == "__main__":
    sys.exit(main())
