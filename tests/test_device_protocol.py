"""Tests for the IJarvisDeviceProtocol camera stream-source hook."""

import asyncio
import inspect

from jarvis_command_sdk import (
    DeviceControlResult,
    DiscoveredDevice,
    IJarvisDeviceProtocol,
)


class _MinimalProtocol(IJarvisDeviceProtocol):
    """A protocol that implements only the abstract members."""

    @property
    def protocol_name(self) -> str:
        return "minimal"

    @property
    def supported_domains(self) -> list[str]:
        return ["light"]

    async def discover(self, timeout: float = 5.0) -> list[DiscoveredDevice]:
        return []

    async def control(self, ip, action, data=None, **kwargs) -> DeviceControlResult:
        return DeviceControlResult(success=True, entity_id="x", action=action)

    async def get_state(self, ip, **kwargs):
        return {}


def _camera() -> DiscoveredDevice:
    return DiscoveredDevice(
        name="Front Door",
        domain="camera",
        manufacturer="",
        model="",
        protocol="minimal",
        entity_id="front_door",
        cloud_id="enterprises/p/devices/XYZ",
    )


def test_minimal_protocol_instantiates():
    """A protocol overriding only the abstract members must instantiate —
    get_stream_source must NOT be abstract."""
    _MinimalProtocol()


def test_get_stream_source_default_returns_none():
    """The default hook returns None so protocols without camera support are inert."""
    proto = _MinimalProtocol()
    assert asyncio.run(proto.get_stream_source(_camera())) is None


def test_get_stream_source_is_async():
    """The hook is async so implementations can do I/O (e.g. an SDM capability GET)."""
    assert inspect.iscoroutinefunction(IJarvisDeviceProtocol.get_stream_source)


def test_get_stream_source_is_optional_not_required():
    """It must stay off required_methods so every installed protocol keeps loading."""
    assert "get_stream_source" not in IJarvisDeviceProtocol.__forge_hints__["required_methods"]


def test_live_stream_hooks_default_to_none_and_are_optional():
    proto = _MinimalProtocol()
    assert asyncio.run(proto.get_live_stream(_camera())) is None
    assert asyncio.run(proto.extend_live_stream(_camera(), {"token": "t"})) is None
    for name in ("get_live_stream", "extend_live_stream"):
        assert inspect.iscoroutinefunction(getattr(IJarvisDeviceProtocol, name))
        assert name not in IJarvisDeviceProtocol.__forge_hints__["required_methods"]


def test_live_stream_to_dict_is_utc_iso():
    from datetime import datetime, timedelta, timezone

    from jarvis_command_sdk import LiveStream

    est = timezone(timedelta(hours=-5))
    s = LiveStream("rtsps://example/s?auth=x", datetime(2026, 12, 1, 7, 0, tzinfo=est), {"token": "t"})
    assert s.to_dict() == {
        "url": "rtsps://example/s?auth=x",
        "expires_at": "2026-12-01T12:00:00+00:00",
        "extension": {"token": "t"},
    }
    assert LiveStream("rtsp://cam/live").to_dict() == {"url": "rtsp://cam/live", "expires_at": None, "extension": {}}
    assert LiveStream("rtsp://cam/main", sub_url="rtsp://cam/sub").to_dict() == {
        "url": "rtsp://cam/main", "expires_at": None, "extension": {}, "sub_url": "rtsp://cam/sub"}


def test_webrtc_stream_hooks_default_to_none_and_are_optional():
    proto = _MinimalProtocol()
    assert asyncio.run(proto.get_webrtc_stream(_camera(), "v=0")) is None
    assert asyncio.run(proto.extend_webrtc_stream(_camera(), {"media_session_id": "m"})) is None
    for name in ("get_webrtc_stream", "extend_webrtc_stream"):
        assert inspect.iscoroutinefunction(getattr(IJarvisDeviceProtocol, name))
        assert name not in IJarvisDeviceProtocol.__forge_hints__["required_methods"]


def test_webrtc_stream_to_dict():
    from datetime import datetime, timezone

    from jarvis_command_sdk import WebRtcStream

    s = WebRtcStream("v=0 answer", datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc), {"media_session_id": "m1"})
    assert s.to_dict() == {"answer_sdp": "v=0 answer", "expires_at": "2026-12-01T12:00:00+00:00",
                           "extension": {"media_session_id": "m1"}}
