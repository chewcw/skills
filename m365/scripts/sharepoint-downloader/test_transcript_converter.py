"""Task 3: transcript converter tests (TDD)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

SAMPLE_JSON = (
    '{"entries":['
    '{"startOffset":"00:00:01.000","endOffset":"00:00:03.500","speakerDisplayName":"Alice","text":"Hello"},'
    '{"startOffset":"00:00:03.500","endOffset":"00:00:05.000","speakerDisplayName":"Alice","text":"world"},'
    '{"startOffset":"00:00:05.000","endOffset":"00:00:07.000","speakerDisplayName":"Bob","text":"Hi there"}'
    ']}'
)


def test_to_vtt_basic():
    from transcript_converter import to_vtt

    result = to_vtt(SAMPLE_JSON)
    assert "WEBVTT" in result
    assert "Alice" in result
    assert "Hello" in result
    assert "00:00:01.000 --> 00:00:03.500" in result


def test_to_grouped_vtt_basic():
    from transcript_converter import to_grouped_vtt

    result = to_grouped_vtt(SAMPLE_JSON)
    assert "Alice: Hello world" in result
    assert "Bob: Hi there" in result


def test_empty_entries():
    from transcript_converter import to_vtt, to_grouped_vtt

    assert "WEBVTT" in to_vtt('{"entries":[]}')
    assert to_grouped_vtt('{"entries":[]}') == ""
