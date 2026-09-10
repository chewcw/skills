#!/usr/bin/env python3
"""SharePoint CLI using Microsoft Graph and existing M365 auth."""
import argparse
import json
import os
import sys
import urllib.request
import urllib.error
import urllib.parse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

try:
    from m365_common import load_token_via_msal, load_token, graph_request, GRAPH_BASE
except ImportError as e:
    print(json.dumps({"status":"error","message":"Failed to import m365_common: " + str(e)}), file=sys.stderr)
    sys.exit(2)


def cmd_search(args):
    if not args.keyword:
        print(json.dumps({"status":"error","subcommand":"search","message":"Keyword required","exit_code":2}))
        return 2
    quoted_keyword = urllib.parse.quote(args.keyword)
    url = f"/search(q='{quoted_keyword}')"
    req = urllib.request.Request(
        GRAPH_BASE + url,
        headers={"Authorization": f"Bearer {args.token}"},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            result_data = json.loads(resp.read())
        items = result_data.get("value", [])
        results = [{"name": i.get("name"), "id": i.get("id"), "webUrl": i.get("webUrl")} for i in items]
        result = {"subcommand":"search","count":len(results),"results":results,"keyword":args.keyword,"drive_id":args.drive_id}
        print(json.dumps(result, indent=2))
        return 0
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(json.dumps({"status":"error","subcommand":"search","message":f"Graph HTTP {e.code}","body":body}))
        return 1
    except Exception as e:
        print(json.dumps({"status":"error","subcommand":"search","message":str(e)}))
        return 1


def cmd_sites_search(args):
    query = args.query if args.query else "*"
    encoded_query = urllib.parse.quote(query)
    url = f"/sites?search={encoded_query}&$select=id,name,displayName,webUrl"
    result_data = graph_request(url, args.token)
    if result_data is None:
        print(json.dumps({"status":"error","subcommand":"sites-search","message":"Graph request failed","query":query}))
        return 1
    value = result_data.get("value", [])
    sites = [{"id": s.get("id"), "name": s.get("displayName"), "url": s.get("webUrl")} for s in value]
    result = {"subcommand":"sites-search","count":len(sites),"sites":sites,"query":query}
    print(json.dumps(result, indent=2))
    return 0


def cmd_sites_followed(args):
    url = "/me/followedSites?$select=id,displayName,webUrl"
    result_data = graph_request(url, args.token)
    if result_data is None:
        print(json.dumps({"status":"error","subcommand":"sites-followed","message":"Graph request failed"}))
        return 1
    value = result_data.get("value", [])
    sites = [{"id": s.get("id"), "name": s.get("displayName"), "url": s.get("webUrl")} for s in value]
    result = {"subcommand":"sites-followed","count":len(sites),"sites":sites}
    print(json.dumps(result, indent=2))
    return 0


def cmd_sites(args):
    url = "/sites?$select=id,name,displayName,webUrl"
    result_data = graph_request(url, args.token)
    if result_data is None:
        print(json.dumps({"status":"error","subcommand":"sites","message":"Graph request failed"}))
        return 1
    value = result_data.get("value", [])
    sites = [{"id": s.get("id"), "name": s.get("displayName"), "url": s.get("webUrl")} for s in value]
    result = {"subcommand":"sites","count":len(sites),"sites":sites,"note":"Requires application permissions (not delegated)"}
    print(json.dumps(result, indent=2))
    return 0


def cmd_drives(args):
    url = f"/sites/{args.site_id}/drives?$select=id,name,driveType"
    result_data = graph_request(url, args.token)
    if result_data is None:
        print(json.dumps({"status":"error","subcommand":"drives","message":"Graph request failed","site_id":args.site_id}))
        return 1
    value = result_data.get("value", [])
    drives = [{"id": d.get("id"), "name": d.get("name"), "type": d.get("driveType")} for d in value]
    result = {"subcommand":"drives","site_id":args.site_id,"count":len(drives),"drives":drives}
    print(json.dumps(result, indent=2))
    return 0


def cmd_items(args):
    url = f"/sites/{args.site_id}/lists/{args.list_id}/items?$select=id,fields,createdBy,modified"
    result_data = graph_request(url, args.token)
    if result_data is None:
        print(json.dumps({"status":"error","subcommand":"items","message":"Graph request failed","list_id":args.list_id}))
        return 1
    value = result_data.get("value", [])
    items = [{"id": i.get("id"), "fields": i.get("fields"), "createdBy": i.get("createdBy"), "modified": i.get("modified")} for i in value]
    result = {"subcommand":"items","list_id":args.list_id,"site_id":args.site_id,"count":len(items),"items":items}
    print(json.dumps(result, indent=2))
    return 0


def cmd_download(args):
    url = f"/drives/{args.drive_id}/items/{args.item_id}/content"
    req = urllib.request.Request(
        GRAPH_BASE + url,
        headers={"Authorization": f"Bearer {args.token}"},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            data = resp.read()
        with open(args.output, "wb") as f:
            f.write(data)
        result = {
            "subcommand":"download",
            "id":args.item_id,
            "name":args.output,
            "webUrl":None,
            "drive_id":args.drive_id,
            "item_id":args.item_id,
            "output_path":args.output,
            "bytes_written":len(data),
            "status":"success"
        }
        print(json.dumps(result, indent=2))
        return 0
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(json.dumps({"status":"error","subcommand":"download","message":f"Graph HTTP {e.code}","body":body}))
        return 1
    except Exception as e:
        print(json.dumps({"status":"error","subcommand":"download","message":str(e)}))
        return 1


def cmd_upload(args):
    import os
    if not os.path.exists(args.file):
        print(json.dumps({"status":"error","subcommand":"upload","message":"File not found","file":args.file,"exit_code":2}))
        return 2
    filename = os.path.basename(args.file)
    with open(args.file, "rb") as f:
        content = f.read()
    url = f"/drives/{args.drive_id}/items/{args.parent_id}:/{filename}:/content"
    req = urllib.request.Request(
        GRAPH_BASE + url,
        data=content,
        headers={
            "Authorization": f"Bearer {args.token}",
            "Content-Type": "application/octet-stream",
        },
        method="PUT",
    )
    try:
        with urllib.request.urlopen(req) as resp:
            result_data = json.loads(resp.read())
        result = {
            "subcommand":"upload",
            "id":result_data.get("id"),
            "name":result_data.get("name"),
            "webUrl":result_data.get("webUrl"),
            "drive_id":args.drive_id,
            "parent_id":args.parent_id,
            "filename":filename,
            "status":"success",
        }
        print(json.dumps(result, indent=2))
        return 0
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(json.dumps({"status":"error","subcommand":"upload","message":f"Graph HTTP {e.code}","body":body}))
        return 1
    except Exception as e:
        print(json.dumps({"status":"error","subcommand":"upload","message":str(e)}))
        return 1


def cmd_move(args):
    url = f"/drives/{args.drive_id}/items/{args.item_id}"
    body = json.dumps({"parentReference":{"id":args.target_folder_id}}).encode()
    req = urllib.request.Request(
        GRAPH_BASE + url,
        data=body,
        headers={
            "Authorization": f"Bearer {args.token}",
            "Content-Type": "application/json",
        },
        method="PATCH",
    )
    try:
        with urllib.request.urlopen(req) as resp:
            result_data = json.loads(resp.read())
        result = {
            "subcommand":"move",
            "id":result_data.get("id"),
            "name":result_data.get("name"),
            "parentReference":result_data.get("parentReference"),
            "status":"success",
        }
        print(json.dumps(result, indent=2))
        return 0
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(json.dumps({"status":"error","subcommand":"move","message":f"Graph HTTP {e.code}","body":body}))
        return 1
    except Exception as e:
        print(json.dumps({"status":"error","subcommand":"move","message":str(e)}))
        return 1


def cmd_update_item(args):
    try:
        fields = json.loads(args.fields_json)
    except json.JSONDecodeError as e:
        print(json.dumps({"status":"error","subcommand":"update-item","message":"Invalid fields JSON","detail":str(e)}))
        return 2
    url = f"/sites/root/lists/{args.list_id}/items/{args.item_id}/fields"
    body = json.dumps({"fields": fields}).encode()
    req = urllib.request.Request(
        GRAPH_BASE + url,
        data=body,
        headers={
            "Authorization": f"Bearer {args.token}",
            "Content-Type": "application/json",
        },
        method="PATCH",
    )
    try:
        with urllib.request.urlopen(req) as resp:
            result_data = json.loads(resp.read())
        result = {
            "subcommand":"update-item",
            "list_id":args.list_id,
            "item_id":args.item_id,
            "status":"success",
            "response_id":result_data.get("id"),
        }
        if not result["response_id"]:
            result["status"] = "warning"
            result["message"] = "Response did not contain id"
        print(json.dumps(result, indent=2))
        return 0
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(json.dumps({"status":"error","subcommand":"update-item","message":f"Graph HTTP {e.code}","body":body}))
        return 1
    except Exception as e:
        print(json.dumps({"status":"error","subcommand":"update-item","message":str(e)}))
        return 1


def main():
    parser = argparse.ArgumentParser(description="SharePoint CLI via Microsoft Graph")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("sites", help="List SharePoint sites")
    sub.add_parser("sites-followed", help="List sites followed by the user (delegated Sites.Read.All)")
    search_p = sub.add_parser("sites-search", help="Search SharePoint sites (delegated Sites.Read.All); empty query = '*'")
    search_p.add_argument("--query", default="", help="Search term (default empty = '*')")
    search_p = sub.add_parser("search", help="Keyword search in drive")
    search_p.add_argument("--drive-id", required=True)
    search_p.add_argument("--keyword", required=True)
    drives_p = sub.add_parser("drives", help="List document libraries")
    drives_p.add_argument("--site-id", required=True)
    items_p = sub.add_parser("items", help="List list items")
    items_p.add_argument("--list-id", required=True)
    items_p.add_argument("--site-id", default="root")
    move_p = sub.add_parser("move", help="Move item to folder")
    move_p.add_argument("--drive-id", required=True)
    move_p.add_argument("--item-id", required=True)
    move_p.add_argument("--target-folder-id", required=True)
    up_p = sub.add_parser("upload", help="Upload file to drive folder")
    up_p.add_argument("--drive-id", required=True)
    up_p.add_argument("--parent-id", required=True)
    up_p.add_argument("--file", required=True)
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
    token = load_token(scopes=["Sites.Read.All", "Files.ReadWrite.All"])
    args.token = token
    return cmd_search(args) if args.command == "search" else \
           cmd_sites_followed(args) if args.command == "sites-followed" else \
           cmd_sites_search(args) if args.command == "sites-search" else \
           cmd_sites(args) if args.command == "sites" else \
           cmd_drives(args) if args.command == "drives" else \
           cmd_items(args) if args.command == "items" else \
           cmd_upload(args) if args.command == "upload" else \
           cmd_move(args) if args.command == "move" else \
           cmd_download(args) if args.command == "download" else \
           cmd_update_item(args) if args.command == "update-item" else 2

if __name__ == "__main__":
    sys.exit(main())
