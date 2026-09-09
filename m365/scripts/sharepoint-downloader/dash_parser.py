"""DASH manifest parser for SharePoint/Teams video streams.

Port of parseDashManifest from the browser extension's content.js:
- Parse MPD XML (namespace-agnostic via local-name matching)
- Extract one track per Representation (video/audio/muxed)
- Resolve SegmentTemplate -> absolute init/segment URLs
- Detect AES-128-CBC encryption info from ContentProtection
  (urn:mpeg:dash:sea:2012): keyUriTemplate + IV
"""
import base64
import urllib.parse
import xml.etree.ElementTree as ET


def local_name(tag):
    """Strip XML namespace: '{urn:...}MPD' -> 'MPD'."""
    return tag.rsplit("}", 1)[-1]


def find_children(elem, name):
    return [c for c in elem.iter() if local_name(c.tag) == name]


def find_child(elem, name):
    kids = find_children(elem, name)
    return kids[0] if kids else None


def to_absolute(url, base_url):
    """Resolve url against base_url; pass through if already absolute."""
    if not url:
        return url
    if url.startswith(("http://", "https://")):
        return url
    return urllib.parse.urljoin(base_url, url)


def expand_template(template, values):
    """Expand $Name$ placeholders and {%Name} templates."""
    out = template
    for key, val in values.items():
        out = out.replace(f"${key}$", str(val))
        out = out.replace("{%" + key + "}", str(val))
    return out


def hex_to_bytes(hex_str):
    return bytes.fromhex(hex_str)


def _detect_encryption(repr_or_set):
    """Find AES-128-CBC (DASH-SEA) ContentProtection info, or None."""
    for cp in find_children(repr_or_set, "ContentProtection"):
        scheme = cp.get("schemeIdUri", "")
        if "urn:mpeg:dash:sea:2012" not in scheme:
            continue
        enc = {"scheme": "AES-CBC", "keyUriTemplate": None, "iv": None}
        sea = find_child(cp, "SegmentEncryption")
        if sea is not None:
            key_uri = find_child(sea, "KeyUriTemplate")
            if key_uri is not None and key_uri.text:
                enc["keyUriTemplate"] = key_uri.text.strip()
            iv_el = find_child(sea, "IV")
            if iv_el is not None and iv_el.text:
                enc["iv"] = base64.b64decode(iv_el.text.strip())
        if sea is None:
            # Fallback: attributes directly on ContentProtection
            enc["keyUriTemplate"] = cp.get("keyUriTemplate") or enc["keyUriTemplate"]
            iv_attr = cp.get("IV")
            if iv_attr:
                enc["iv"] = base64.b64decode(iv_attr)
        return enc
    return None


def _parse_representation(repr_el, base_url):
    """Build a track dict from a Representation element."""
    mime = repr_el.get("mimeType", "")
    content_type = repr_el.get("contentType", "")
    if not content_type:
        if mime.startswith("video/"):
            content_type = "video"
        elif mime.startswith("audio/"):
            content_type = "audio"
        else:
            content_type = "muxed"

    # BaseURL resolution: representation -> (inherited base_url)
    base_el = find_child(repr_el, "BaseURL")
    repr_base = to_absolute(base_el.text.strip(), base_url) if base_el is not None else base_url

    tmpl_el = find_child(repr_el, "SegmentTemplate")
    if tmpl_el is None:
        # Look one level up (AdaptationSet-level SegmentTemplate)
        parent = None
        # repr_el has no parent link in ElementTree; caller passes context via
        # parse_dash_manifest instead. Without a template there are no segments.
        return None

    init_attr = tmpl_el.get("initialization", "")
    media_attr = tmpl_el.get("media", "")
    start_number = int(tmpl_el.get("startNumber", "1"))
    duration = tmpl_el.get("duration")

    init_url = to_absolute(expand_template(init_attr, {"RepresentationID": repr_el.get("id", "")}), repr_base)

    # Segment count: prefer SegmentTimeline, else derive from MPD duration attr
    segments = []
    timeline = find_child(tmpl_el, "SegmentTimeline")
    if timeline is not None:
        number = start_number
        for s in find_children(timeline, "S"):
            repeat = int(s.get("r", "0")) + 1
            for _ in range(repeat):
                segments.append(to_absolute(expand_template(media_attr, {"Number": number}), repr_base))
                number += 1
    else:
        # SharePoint manifests use fixed segment counts via $Number$ up to a
        # max; without a timeline or duration we scan for a $Number$ template
        # and rely on SegmentTemplate 'timescale'/duration being present in
        # the caller's manifest. Default: single-pass using available metadata
        # is impossible -> caller provides segment_count via attributes if any.
        total = tmpl_el.get("totalSegments")
        if total is not None:
            count = int(total)
        elif duration is not None:
            # duration attr = per-segment ms; MPD-level mediaPresentationDuration
            # unknown here, so caller can post-process. Assume 1 segment minimum.
            count = 1
        else:
            count = 1
        for i in range(count):
            segments.append(
                to_absolute(expand_template(media_attr, {"Number": start_number + i}), repr_base)
            )

    return {
        "id": repr_el.get("id", ""),
        "type": content_type,
        "mimeType": mime,
        "bandwidth": int(repr_el.get("bandwidth", "0")),
        "initUrl": init_url,
        "segments": segments,
        "encryption": None,  # filled by caller (AdaptationSet-level check)
    }


def parse_dash_manifest(manifest_text, manifest_url):
    """Parse DASH MPD XML -> list of track dicts.

    Each track: {id, type, mimeType, bandwidth, initUrl, segments, encryption}.
    encryption is a dict {scheme, keyUriTemplate, iv} for AES-128-CBC or None.
    """
    root = ET.fromstring(manifest_text)
    periods = find_children(root, "Period") or [root]
    tracks = []
    for period in periods:
        for aset in find_children(period, "AdaptationSet"):
            aset_type = aset.get("contentType", "")
            aset_mime = aset.get("mimeType", "")
            aset_enc = _detect_encryption(aset)

            aset_base_el = find_child(aset, "BaseURL")
            aset_base = (
                to_absolute(aset_base_el.text.strip(), manifest_url)
                if aset_base_el is not None
                else manifest_url
            )
            # AdaptationSet-level SegmentTemplate inherited by representations
            aset_tmpl = find_child(aset, "SegmentTemplate")

            for repr_el in find_children(aset, "Representation"):
                mime = repr_el.get("mimeType", "") or aset_mime
                ctype = repr_el.get("contentType", "") or aset_type
                if not ctype:
                    if mime.startswith("video/"):
                        ctype = "video"
                    elif mime.startswith("audio/"):
                        ctype = "audio"
                    else:
                        ctype = "muxed"

                repr_base_el = find_child(repr_el, "BaseURL")
                repr_base = (
                    to_absolute(repr_base_el.text.strip(), aset_base)
                    if repr_base_el is not None
                    else aset_base
                )
                tmpl_el = find_child(repr_el, "SegmentTemplate") or aset_tmpl
                if tmpl_el is None:
                    continue

                init_attr = tmpl_el.get("initialization", "")
                media_attr = tmpl_el.get("media", "")
                start_number = int(tmpl_el.get("startNumber", "1"))

                init_url = to_absolute(
                    expand_template(init_attr, {"RepresentationID": repr_el.get("id", "")}),
                    repr_base,
                )

                segments = []
                timeline = find_child(tmpl_el, "SegmentTimeline")
                if timeline is not None:
                    number = start_number
                    for s in find_children(timeline, "S"):
                        repeat = int(s.get("r", "0")) + 1
                        for _ in range(repeat):
                            segments.append(
                                to_absolute(expand_template(media_attr, {"Number": number}), repr_base)
                            )
                            number += 1
                else:
                    total = tmpl_el.get("totalSegments")
                    count = int(total) if total is not None else 1
                    for i in range(count):
                        segments.append(
                            to_absolute(
                                expand_template(media_attr, {"Number": start_number + i}), repr_base
                            )
                        )

                tracks.append(
                    {
                        "id": repr_el.get("id", ""),
                        "type": ctype,
                        "mimeType": mime,
                        "bandwidth": int(repr_el.get("bandwidth", "0")),
                        "initUrl": init_url,
                        "segments": segments,
                        "encryption": aset_enc or _detect_encryption(repr_el),
                    }
                )
    return tracks
