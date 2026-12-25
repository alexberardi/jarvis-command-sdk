"""RequestInformation.content_filter: what a child speaker/user may hear (None = no filter)."""
from jarvis_command_sdk import RequestInformation


def test_content_filter_defaults_none():
    r = RequestInformation(voice_command="x", conversation_id="c")
    assert r.content_filter is None  # adult / unknown speaker / older CC → no filter


def test_content_filter_carried():
    r = RequestInformation(voice_command="x", conversation_id="c", content_filter="no_explicit")
    assert r.content_filter == "no_explicit"
