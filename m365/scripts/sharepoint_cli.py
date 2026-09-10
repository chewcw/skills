#!/usr/bin/env python3
"""SharePoint CLI using Microsoft Graph and existing M365 auth."""
import argparse
import json
import sys
import urllib.request
import urllib.error

# Prevent circular import conflict with scripts/calendar.py
# Import urllib modules before modifying sys.path
SCRIPT_DIR = __file__.replace("sharepoint_cli.py", "")
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    from m365_common import load_token_via_msal, graph_request, GRAPH_BASE
except ImportError as e:
    print(json.dumps({"status":"error","message":"Failed to import m365_common: " + str(e)}), file=sys.stderr)
    sys.exit(2)


def cmd_sites(args):
    url = "/sites?$select=id,name,displayName,webUrl"
    result_data = graph_request(url, args.token)
    if result_data is None:
        print(json.dumps({"status":"error","subcommand":"sites","message":"Graph request failed"}))
        return 1
    value = result_data.get("value", [])
    sites = [{"id": s.get("id"), "name": s.get("displayName"), "url": s.get("webUrl")} for s in value]
    result = {"subcommand":"sites","count":len(sites),"sites":sites}
    print(json.dumps(result, indent=2))
    return 0


def cmd_drives(args):
    result = {"subcommand":"drives","site_id":args.site_id,"status":"stub","note":"GET /sites/{site-id}/drives"}
    print(json.dumps(result, indent=2))
    return 0


def cmd_items(args):
    result = {"subcommand":"items","list_id":args.list_id,"site_id":args.site_id,"status":"stub","note":"GET /sites/{site-id}/lists/{list-id}/items"}
    print(json.dumps(result, indent=2))
    return 0


def cmd_download(args):
    result = {"subcommand":"download","site_id":args.site_id,"drive_id":args.drive_id,"item_id":args.item_id,"status":"stub","note":"GET /sites/{site-id}/drives/{drive-id}/items/{item-id}"}
    print(json.dumps(result, indent=2))
    return 0


def cmd_update_item(args):
    result = {"subcommand":"update-item","list_id":args.list_id,"item_id":args.item_id,"fields_json":args.fields_json,"status":"stub","note":"PATCH /sites/{site-id}/lists/{list-id}/items/{item-id}/fields"}
    print(json.dumps(result, indent=2))
    return 0


def main():
    parser = argparse.ArgumentParser(description="SharePoint CLI via Microsoft Graph")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("sites", help="List SharePoint sites")
    drives_p = sub.add_parser("drives", help="List document libraries")
    drives_p.add_argument("--site-id", required=True)
    items_p = sub.add_parser("items", help="List list items")
    items_p.add_argument("--list-id", required=True)
    items_p.add_argument("--site-id", default="root")
    dl_p = sub.add_parser("download", help="Download a file from a drive")
    dl_p.add_argument("--site-id", required=True)
    dl_p.add_argument("--drive-id", required=True)
    dl_p.add_argument("--item-id", required=True)
    dl_p.add_argument("--output", default="downloaded_file")
    up_p = sub.add_parser("update-item", help="Update a list item fields")
    up_p.add_argument("--list-id", required=True)
    up_p.add_argument("--item-id", required=True)
    up_p.add_argument("--fields-json", required=True)
    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(2)
    token = load_token_via_msal(scopes=["Sites.Read.All", "Files.ReadWrite.All"])
    args.token = token
    return cmd_sites(args) if args.command == "sites" else \
           cmd_drives(args) if args.command == "drives" else \
           cmd_items(args) if args.command == "items" else \
           cmd_download(args) if args.command == "download" else \
           cmd_update_item(args) if args.command == "update-item" else 2

if __name__ == "__main__":
    sys.exit(main())
