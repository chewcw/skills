import sys
sys.path.insert(0, "scripts")
from outlook_transcript_inspector.inspector import NoTranscriptButtonError

def test_no_transcript_button_exception_exists():
    assert issubclass(NoTranscriptButtonError, Exception)
