"""IJarvisCamera — what a camera package adds to its device protocol.

A camera package's protocol class subclasses both ``IJarvisDeviceProtocol`` (discovery, state,
controls, and the stream hooks ``get_live_stream`` / ``get_webrtc_stream``) and ``IJarvisCamera``:

    class ReolinkProtocol(IJarvisDeviceProtocol, IJarvisCamera):
        def camera_capabilities(self, device):
            return CameraCapabilities(doorbell=True, talk=True, snapshot=True, chime_mute=True,
                                      events={CameraEvent.RING, CameraEvent.PERSON})

        async def watch_events(self):
            async for press in my_camera_push_feed():
                yield CameraEvent(entity_id=press.entity_id, kind=CameraEvent.RING)

Jarvis never names a vendor: features check ``CameraCapabilities``, and react to
``CameraEvent`` kinds. The node runs ``watch_events()`` for you (started with the package,
restarted if it stops, stopped on uninstall) and forwards each event to Jarvis; you write no
daemon and never talk to Jarvis yourself.

Session hygiene is the package's job: reuse one login per camera, log out when stopping
(``finally``), back off when the camera refuses a login (many lock the account after a few
failures), and handle each camera on its own task so a slow one doesn't hold up the others.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncIterator, ClassVar

from .device_protocol import DiscoveredDevice


@dataclass
class CameraCapabilities:
    """What one camera can do, so features check abilities rather than brands.

    ``talk``: Jarvis can play a member's voice on the camera's speaker (an ONVIF RTSP
    backchannel on the stream ``get_live_stream`` returns; Jarvis checks the stream itself).
    ``snapshot``: ``get_snapshot`` returns a picture (otherwise Jarvis grabs a stream frame).
    ``chime_mute``: ``set_chime_muted`` works. ``events``: the ``CameraEvent`` kinds
    ``watch_events`` can report for this camera.
    """

    doorbell: bool = False
    talk: bool = False
    snapshot: bool = False
    chime_mute: bool = False
    events: set[str] = field(default_factory=set)

    def to_dict(self) -> dict[str, Any]:
        return {
            "doorbell": self.doorbell,
            "talk": self.talk,
            "snapshot": self.snapshot,
            "chime_mute": self.chime_mute,
            "events": sorted(self.events),
        }


@dataclass
class CameraEvent:
    """Something a camera reported. ``entity_id`` is the one ``discover()`` gave the camera.

    ``kind`` is one of the constants below. ``at`` defaults to now (UTC). ``detail`` is free
    form for the package's own extra facts (e.g. a zone name); Jarvis doesn't depend on it.
    Report ``RING`` for every press; the node never drops or delays it. Repeated motion and
    detections from one camera are coalesced by the node, so report them as they come.
    """

    RING: ClassVar[str] = "ring"
    MOTION: ClassVar[str] = "motion"
    PERSON: ClassVar[str] = "person"
    VEHICLE: ClassVar[str] = "vehicle"
    ANIMAL: ClassVar[str] = "animal"
    PACKAGE: ClassVar[str] = "package"
    ONLINE: ClassVar[str] = "online"
    OFFLINE: ClassVar[str] = "offline"
    KINDS: ClassVar[frozenset[str]] = frozenset(
        {"ring", "motion", "person", "vehicle", "animal", "package", "online", "offline"})

    entity_id: str
    kind: str
    at: datetime | None = None
    detail: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.kind not in self.KINDS:
            raise ValueError(f"unknown camera event kind {self.kind!r}; use one of {sorted(self.KINDS)}")
        if not self.entity_id:
            raise ValueError("a camera event needs the camera's entity_id")
        if self.at is None:
            self.at = datetime.now(timezone.utc)

    def to_dict(self) -> dict[str, Any]:
        assert self.at is not None
        return {
            "entity_id": self.entity_id,
            "kind": self.kind,
            "at": self.at.astimezone(timezone.utc).isoformat(),
            "detail": self.detail,
        }


class IJarvisCamera(ABC):
    """Camera abilities, mixed into a camera package's ``IJarvisDeviceProtocol`` class.

    Only ``camera_capabilities`` is required; the rest are optional and default to "not
    supported". The live stream comes from the device protocol's ``get_live_stream`` (or
    ``get_webrtc_stream``).
    """

    __forge_hints__ = {
        "component_type": "device_protocol",
        "entry_file": "protocol.py",
        "convention_dir": "device_families/{name}/",
        "base_class": "IJarvisCamera",
        "required_methods": ["camera_capabilities"],
        "tips": [
            "Subclass both IJarvisDeviceProtocol and IJarvisCamera; cameras use domain 'camera'",
            "camera_capabilities(device) says what the camera can do: doorbell, talk, snapshot, chime_mute, events",
            "get_live_stream (on the device protocol) returns the rtsp(s):// URL; use a view-only camera user",
            "watch_events() is an async generator yielding CameraEvent; the node runs and restarts it",
            "Yield CameraEvent.RING for every doorbell press; the node coalesces repeated motion for you",
            "Reuse one login per camera, log out in finally, and back off when a login is refused",
            "set_chime_muted(device, seconds) mutes for a duration so it expires even if Jarvis stops; 0 unmutes",
        ],
        "example_import": "from jarvis_command_sdk import IJarvisDeviceProtocol, IJarvisCamera, CameraCapabilities, CameraEvent",
    }

    @abstractmethod
    def camera_capabilities(self, device: DiscoveredDevice) -> CameraCapabilities:
        """What this camera can do. Called when the camera is scanned; keep it cheap (no
        network call when the answer is known from the model)."""
        ...

    async def get_snapshot(self, device: DiscoveredDevice) -> bytes | None:
        """A current picture from the camera, as JPEG bytes, or None.

        Optional: without it Jarvis grabs a frame from the live stream, which is slower.
        """
        return None

    async def set_chime_muted(self, device: DiscoveredDevice, seconds: int) -> bool:
        """Silence the doorbell's chime for ``seconds`` (0 unmutes); True when the camera took it.

        Use the camera's own timed mute where it has one, so the chime comes back by itself
        even if Jarvis or the node stops. Optional: default False (not supported).
        """
        return False

    def watch_events(self) -> AsyncIterator[CameraEvent] | None:
        """The package's camera events, for all its cameras, as an async generator.

        Implement it as ``async def watch_events(self): ... yield CameraEvent(...)``. It should
        run until cancelled: hold the cameras' event connections open and yield as events
        arrive; clean up in ``finally``. If it returns or raises, the node restarts it after a
        delay; changed secrets restart it too. Optional: default None (no events).
        """
        return None
