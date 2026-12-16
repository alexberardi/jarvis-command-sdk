"""IJarvisDeviceProtocol — Interface for device family protocol adapters.

Each implementation handles discovery and control for one manufacturer/protocol
(e.g., LIFX LAN, TP-Link Kasa, Govee cloud).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Literal

from .authentication import AuthenticationConfig
from .button import IJarvisButton
from .secret import IJarvisSecret


@dataclass
class DiscoveredDevice:
    """A device found during scanning (LAN or cloud)."""

    name: str
    domain: str
    manufacturer: str
    model: str
    protocol: str
    entity_id: str
    local_ip: str | None = None
    mac_address: str | None = None
    cloud_id: str | None = None
    device_class: str | None = None
    is_controllable: bool = True
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class InputRequest:
    """Request for user input during a device operation (e.g. PIN entry for pairing).

    When returned inside a DeviceControlResult, the mobile app shows a dialog
    matching the input type, then sends a follow-up control action with the
    user's response.
    """

    type: str  # "pin", "text", "confirm"
    prompt: str  # "Enter the PIN shown on your Apple TV"
    session_id: str  # Opaque ID for the follow-up action
    follow_up_action: str = "pair_finish"  # Action name for the follow-up control call

    def to_dict(self) -> dict[str, str]:
        return {
            "type": self.type,
            "prompt": self.prompt,
            "session_id": self.session_id,
            "follow_up_action": self.follow_up_action,
        }


@dataclass
class LiveStream:
    """A camera's live stream, as a URL Jarvis can play directly.

    ``url`` is an ``rtsp://`` or ``rtsps://`` URL whose credentials are short-lived (a stream
    token, not an account password or refresh token): Jarvis keeps it in memory only while
    someone watches. ``expires_at`` (UTC) is when the URL stops working, if it does; Jarvis
    calls ``extend_live_stream`` before then. ``extension`` is opaque to Jarvis and handed back
    to ``extend_live_stream`` (e.g. a provider's extension token).

    ``sub_url``, optional, is the camera's low-resolution stream with the same lifetime: Jarvis
    watches it continuously when the household turns that on for the camera (watching counts as
    someone watching), and opens ``url`` only for a visit.
    """

    url: str
    expires_at: datetime | None = None
    extension: dict[str, Any] = field(default_factory=dict)
    sub_url: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d = {
            "url": self.url,
            "expires_at": self.expires_at.astimezone(timezone.utc).isoformat() if self.expires_at else None,
            "extension": self.extension,
        }
        if self.sub_url:
            d["sub_url"] = self.sub_url
        return d


@dataclass
class WebRtcStream:
    """A camera's WebRTC live stream: the provider's SDP answer to Jarvis's offer.

    For cameras whose provider only offers WebRTC (e.g. newer Nest doorbells). Jarvis builds a
    receive-only offer, the protocol makes the provider call with it and returns ``answer_sdp``. ``expires_at`` (UTC) is when
    the session ends unless extended; ``extension`` is opaque to Jarvis and handed back to
    ``extend_webrtc_stream`` (e.g. the provider's media session id).
    """

    answer_sdp: str
    expires_at: datetime | None = None
    extension: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "answer_sdp": self.answer_sdp,
            "expires_at": self.expires_at.astimezone(timezone.utc).isoformat() if self.expires_at else None,
            "extension": self.extension,
        }


@dataclass
class DeviceControlResult:
    """Result of a device control operation."""

    success: bool
    entity_id: str
    action: str
    error: str | None = None
    input_required: InputRequest | None = None


class IJarvisDeviceProtocol(ABC):
    """Interface for manufacturer-specific device protocols.

    Each implementation handles discovery and control for one manufacturer
    or protocol (e.g., LIFX LAN, TP-Link Kasa, Govee cloud). Protocols
    are used by the control_device command to interact with smart home devices.
    """

    __forge_hints__ = {
        "component_type": "device_protocol",
        "entry_file": "protocol.py",
        "convention_dir": "device_families/{name}/",
        "base_class": "IJarvisDeviceProtocol",
        "required_methods": [
            "protocol_name", "supported_domains", "discover", "control", "get_state",
        ],
        "tips": [
            "protocol_name should be short and lowercase (e.g., 'lifx', 'kasa', 'govee')",
            "supported_domains use HA-style names: 'light', 'switch', 'climate', 'cover', etc.",
            "discover() scans the network (LAN) or queries a cloud API to find devices",
            "control() sends actions like 'turn_on', 'turn_off', 'set_brightness' to a device",
            "get_state() returns the current state of a device (on/off, brightness, temperature, etc.)",
            "connection_type defaults to 'lan' — override to 'cloud' or 'hybrid' as needed",
            "cameras: get_live_stream() returns a LiveStream (an rtsp(s):// URL with short-lived credentials only)",
            "WebRTC-only cameras: get_webrtc_stream(device, offer_sdp) returns a WebRtcStream (the provider's answer)",
            "cameras also subclass IJarvisCamera: capabilities, snapshot, chime mute, and watch_events() for doorbell presses and detections",
        ],
        "example_import": "from jarvis_command_sdk import IJarvisDeviceProtocol, DiscoveredDevice, DeviceControlResult, JarvisSecret",
    }

    @property
    @abstractmethod
    def protocol_name(self) -> str:
        """Short protocol identifier (e.g., 'lifx', 'kasa')."""
        ...

    @property
    @abstractmethod
    def supported_domains(self) -> list[str]:
        """HA-style domains this protocol can control."""
        ...

    @property
    def connection_type(self) -> Literal["lan", "cloud", "hybrid"]:
        """How this family connects to devices."""
        return "lan"

    @property
    def required_secrets(self) -> list[IJarvisSecret]:
        """Secrets this family needs to function."""
        return []

    @property
    def friendly_name(self) -> str:
        """Human-readable display name."""
        return self.protocol_name.replace("_", " ").title()

    @property
    def description(self) -> str:
        """Short description for the mobile UI."""
        return ""

    @property
    def authentication(self) -> AuthenticationConfig | None:
        """OAuth or other auth config for this device family."""
        return None

    @property
    def supported_actions(self) -> list[IJarvisButton]:
        """Default device control buttons."""
        return [
            IJarvisButton("Turn On", "turn_on", "primary", "power"),
            IJarvisButton("Turn Off", "turn_off", "secondary", "power-off"),
        ]

    def store_auth_values(self, values: dict[str, str]) -> None:
        """Store auth tokens/values received from OAuth flow."""

    async def on_removed(self, device: Any, **kwargs: Any) -> None:
        """Called when a device of this protocol is removed from Jarvis.

        Override to release resources (e.g. unpair a HomeKit accessory so it
        becomes pairable again, or revoke a token). The node invokes this before
        the device record is deleted. Default: no-op (optional hook).
        """

    async def get_live_stream(self, device: DiscoveredDevice) -> LiveStream | None:
        """Return a playable live stream for this camera device, or None.

        Called on the node when a household member opens the camera. Make the provider call
        here (with the secrets this protocol already holds) and return the resulting
        ``rtsp(s)://`` URL; never put long-lived credentials (passwords, refresh tokens,
        client secrets) in it. Return None if the device has no RTSP stream (e.g. a
        WebRTC-only model) or isn't configured. Default: None (optional hook).
        """
        return None

    async def extend_live_stream(self, device: DiscoveredDevice, extension: dict[str, Any]) -> LiveStream | None:
        """Keep a stream from ``get_live_stream`` alive past its ``expires_at``.

        ``extension`` is the dict the previous ``LiveStream`` carried. Return the stream with
        its new expiry (and extension); the open connection should keep working. Return None
        when the stream cannot be extended: Jarvis then ends it and the viewer starts again.
        Default: None (optional hook; streams without ``expires_at`` never need it).
        """
        return None

    async def get_webrtc_stream(self, device: DiscoveredDevice, offer_sdp: str) -> WebRtcStream | None:
        """Answer Jarvis's WebRTC offer for this camera, for providers that offer only WebRTC.

        Called on the node when a household member opens a camera whose ``get_live_stream`` has
        no RTSP stream. ``offer_sdp`` is Jarvis's offer (receive-only, with the media sections
        and codecs the provider requires); pass it to the provider and return its answer. Never
        put long-lived credentials in what you return. Return None when the device has no
        WebRTC stream or isn't configured. Default: None (optional hook).
        """
        return None

    async def extend_webrtc_stream(self, device: DiscoveredDevice, extension: dict[str, Any]) -> WebRtcStream | None:
        """Keep a stream from ``get_webrtc_stream`` alive past its ``expires_at``.

        Return the stream with its new expiry and extension (``answer_sdp`` may be empty: the
        session continues); None when it can't be extended, and Jarvis ends it.
        Default: None (optional hook).
        """
        return None

    async def get_stream_source(self, device: DiscoveredDevice) -> str | None:
        """Legacy: return a go2rtc source URL for live-streaming this camera device.

        Superseded by ``get_live_stream``: jarvisd does not run go2rtc and does not call
        this hook. It remains for the legacy Python node.

        The node hands the returned string to command-center, which registers it
        with go2rtc verbatim — so the protocol, not command-center, owns the
        source format and the choice of streaming transport. Examples:
        ``"nest:?client_id=...&device_id=..."`` (WebRTC — omit the ``protocols``
        param) or the same with ``&protocols=RTSP`` for an RTSP-only device.

        Return None if this protocol has no camera-stream support or the device
        isn't configured. Default: None (optional hook).
        """
        return None

    def watch_states(self) -> "AsyncIterator[str] | None":
        """The entity_id of each device whose state changed, as an async generator (SDK 0.32.0).

        Implement it as ``async def watch_states(self): ... yield entity_id`` over the backend's
        own event stream (MQTT, a websocket), for all its devices. It should run until
        cancelled; clean up in ``finally``. The node runs it for the package's lifetime,
        restarts it after a delay if it returns or raises, and forwards each id as
        :func:`device_state_changed`, so a chart records the new state at once (jarvis-server
        ``docs/CHART-TILES.md`` C17). Yield ids only, never the state: ``get_state`` stays the one
        place it is read. Optional: default None (no watcher; the 5-minute reading still comes).
        """
        return None

    @abstractmethod
    async def discover(self, timeout: float = 5.0) -> list[DiscoveredDevice]:
        """Scan for devices using this protocol."""
        ...

    @abstractmethod
    async def control(
        self,
        ip: str,
        action: str,
        data: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> DeviceControlResult:
        """Send a control command to a device."""
        ...

    @abstractmethod
    async def get_state(self, ip: str, **kwargs: Any) -> dict[str, Any] | None:
        """Query current device state."""
        ...
