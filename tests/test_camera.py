"""IJarvisCamera, CameraCapabilities, CameraEvent (jarvis-server docs/cc/camera-link.md D6, D7)."""

import asyncio
from datetime import datetime, timezone

import pytest

from jarvis_command_sdk import (
    CameraCapabilities,
    CameraEvent,
    DeviceControlResult,
    DiscoveredDevice,
    IJarvisCamera,
    IJarvisDeviceProtocol,
)
from jarvis_command_sdk.forge import generate_spec, generate_spec_markdown

DOOR = DiscoveredDevice(name="Front door", domain="camera", manufacturer="Acme", model="D1",
                        protocol="acme", entity_id="camera.acme_d1_0")


class _Base(IJarvisDeviceProtocol):
    protocol_name = "acme"
    supported_domains = ["camera"]

    async def discover(self, timeout: float = 5.0):
        return [DOOR]

    async def control(self, ip, action, data=None, **kwargs):
        return DeviceControlResult(success=False, entity_id="", action=action)

    async def get_state(self, ip, **kwargs):
        return None


class MinimalCamera(_Base, IJarvisCamera):
    def camera_capabilities(self, device):
        return CameraCapabilities()


class FullCamera(_Base, IJarvisCamera):
    def __init__(self):
        self.muted: list[int] = []

    def camera_capabilities(self, device):
        return CameraCapabilities(doorbell=True, talk=True, snapshot=True, chime_mute=True,
                                  events={CameraEvent.RING, CameraEvent.PERSON})

    async def get_snapshot(self, device):
        return b"\xff\xd8jpeg"

    async def set_chime_muted(self, device, seconds):
        self.muted.append(seconds)
        return True

    async def watch_events(self):
        yield CameraEvent(entity_id=DOOR.entity_id, kind=CameraEvent.RING)
        yield CameraEvent(entity_id=DOOR.entity_id, kind=CameraEvent.PERSON, detail={"zone": "porch"})


def test_capabilities_are_required():
    class NoCaps(_Base, IJarvisCamera):
        pass

    with pytest.raises(TypeError):
        NoCaps()


def test_optional_hooks_default_to_unsupported():
    cam = MinimalCamera()
    assert asyncio.run(cam.get_snapshot(DOOR)) is None
    assert asyncio.run(cam.set_chime_muted(DOOR, 60)) is False
    assert cam.watch_events() is None  # the node starts no watcher for this package
    assert cam.camera_capabilities(DOOR).to_dict() == {
        "doorbell": False, "talk": False, "snapshot": False, "chime_mute": False, "events": []}


def test_full_camera_events_and_hooks():
    cam = FullCamera()
    caps = cam.camera_capabilities(DOOR).to_dict()
    assert caps["events"] == ["person", "ring"]  # sorted: stable on the wire
    assert asyncio.run(cam.get_snapshot(DOOR)).startswith(b"\xff\xd8")
    assert asyncio.run(cam.set_chime_muted(DOOR, 0)) is True and cam.muted == [0]

    async def collect():
        return [e async for e in cam.watch_events()]

    events = asyncio.run(collect())
    assert [e.kind for e in events] == ["ring", "person"]
    assert events[1].to_dict()["detail"] == {"zone": "porch"}


def test_event_kinds_are_closed():
    with pytest.raises(ValueError, match="unknown camera event kind"):
        CameraEvent(entity_id="camera.x", kind="doorbell")
    with pytest.raises(ValueError, match="entity_id"):
        CameraEvent(entity_id="", kind=CameraEvent.RING)
    assert CameraEvent.KINDS == {"ring", "motion", "person", "vehicle", "animal", "package", "online", "offline"}


def test_event_time_defaults_to_now_and_serialises_in_utc():
    before = datetime.now(timezone.utc)
    e = CameraEvent(entity_id="camera.x", kind=CameraEvent.MOTION)
    assert e.at is not None and before <= e.at <= datetime.now(timezone.utc)
    local = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc).astimezone()
    d = CameraEvent(entity_id="camera.x", kind="ring", at=local).to_dict()
    assert d == {"entity_id": "camera.x", "kind": "ring", "at": "2026-12-06T12:00:00+00:00", "detail": {}}


def test_forge_documents_the_camera_interface():
    spec = generate_spec()
    iface = spec["interfaces"]["IJarvisCamera"]
    assert iface["forge_hints"]["component_type"] == "device_protocol"  # a mixin, not a new type
    assert {"CameraCapabilities", "CameraEvent"} <= set(spec["supporting_classes"])
    assert "IJarvisCamera" in generate_spec_markdown()
