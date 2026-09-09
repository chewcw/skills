"""Transcript converter: SharePoint/Teams transcript JSON -> VTT / grouped VTT.

Port of the content.js conversion functions from the browser extension.
"""
import json


def time_to_seconds(t):
    """'HH:MM:SS.mmm' -> seconds (float)."""
    h, m, s = t.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def seconds_to_vtt(seconds):
    """seconds (float) -> 'HH:MM:SS.mmm' VTT timestamp."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def to_vtt(json_text):
    """Convert transcript JSON string to WebVTT text with speaker tags."""
    data = json.loads(json_text)
    entries = data.get("entries", [])
    lines = ["WEBVTT", ""]
    for idx, entry in enumerate(entries, 1):
        start_raw = entry.get("startOffset", "00:00:00.000")
        start = seconds_to_vtt(time_to_seconds(start_raw))
        end_raw = entry.get("endOffset") or start_raw
        end = seconds_to_vtt(time_to_seconds(end_raw))
        speaker = entry.get("speakerDisplayName", "Unknown")
        text = entry.get("text", "")
        lines.append(str(idx))
        lines.append(f"{start} --> {end}")
        lines.append(f"<v {speaker}>{text}")
        lines.append("")
    return "\n".join(lines)


def to_grouped_vtt(json_text):
    """Convert transcript JSON to plain text grouped by consecutive speaker turns."""
    data = json.loads(json_text)
    entries = data.get("entries", [])
    grouped = []
    current_speaker = None
    buffer_text = ""
    for entry in entries:
        speaker = entry.get("speakerDisplayName", "Unknown")
        text = entry.get("text", "")
        if speaker != current_speaker:
            if buffer_text and current_speaker:
                grouped.append(f"{current_speaker}: {buffer_text.strip()}")
            current_speaker = speaker
            buffer_text = text
        else:
            buffer_text += " " + text
    if buffer_text and current_speaker:
        grouped.append(f"{current_speaker}: {buffer_text.strip()}")
    return "\n\n".join(grouped)
