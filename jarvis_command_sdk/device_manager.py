"""IJarvisDeviceManager — Interface for device listing backends.

A DeviceManager collects the full list of devices from a backend
(Home Assistant, Jarvis Direct, etc.) and returns them in a normalized format.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, AsyncIterator

from .authentication import AuthenticationConfig
from .device_protocol import DeviceControlResult
from .secret import IJarvisSecret


@dataclass
class DeviceManagerDevice:
    """Normalized device returned by any device manager."""

    name: str
    domain: str
    entity_id: str
    is_controllable: bool = True
    manufacturer: str | None = None
    model: str | None = None
    protocol: str | None = None
    local_ip: str | None = None
    mac_address: str | None = None
    cloud_id: str | None = None
    device_class: str | None = None
    source: str = "direct"
    area: str | None = None
    state: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


class IJarvisDeviceManager(ABC):
    """Interface for device listing backends.

    A DeviceManager collects the full list of controllable devices from a
    backend (Home Assistant, Jarvis Direct, etc.) and returns them in a
    normalized format. The mobile app displays these in the Devices tab.
    """

    __forge_hints__ = {
        "component_type": "device_manager",
        "entry_file": "manager.py",
        "convention_dir": "device_managers/{name}/",
        "base_class": "IJarvisDeviceManager",
        "required_methods": [
            "name", "friendly_name", "description", "collect_devices",
        ],
        "tips": [
            "name should be short and lowercase (e.g., 'home_assistant', 'jarvis_direct')",
            "friendly_name is shown in the mobile settings UI",
            "can_edit_devices controls whether the mobile app shows edit UI for the device list",
            "collect_devices() should return all devices from this backend in normalized format",
            "get_state() and control() are optional; implement them so displays and the app can read and drive this backend's devices",
            "Use the domain names, action names and state fields from device_types.json (device_type(domain)); translate the backend's own vocabulary inside the manager",
        ],
        "example_import": "from jarvis_command_sdk import IJarvisDeviceManager, DeviceManagerDevice, JarvisSecret",
    }

    @property
    @abstractmethod
    def name(self) -> str:
        """Short identifier (e.g., 'home_assistant', 'jarvis_direct')."""
        ...

    @property
    @abstractmethod
    def friendly_name(self) -> str:
        """Human-readable display name."""
        ...

    @property
    def description(self) -> str:
        """Short description for mobile settings UI."""
        return ""

    @property
    @abstractmethod
    def can_edit_devices(self) -> bool:
        """Whether mobile should show an edit UI for the device list."""
        ...

    @property
    def required_secrets(self) -> list[IJarvisSecret]:
        """Secrets needed for this manager to function."""
        return []

    @property
    def authentication(self) -> AuthenticationConfig | None:
        """OAuth or other auth config, if any."""
        return None

    @abstractmethod
    async def collect_devices(self) -> list[DeviceManagerDevice]:
        """Collect the full device list from this backend."""
        ...

    async def get_state(self, device: DeviceManagerDevice) -> dict[str, Any] | None:
        """The device's current state, keyed by device_type(device.domain)["state_fields"].

        Include "available_features" (a subset of the type's "features") when the device
        supports only some of them. None means this manager can't read state.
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

    async def control(
        self,
        device: DeviceManagerDevice,
        action: str,
        data: dict[str, Any] | None = None,
    ) -> DeviceControlResult:
        """Run a catalogue action (device_type(device.domain)["actions"] or "features") on the device."""
        return DeviceControlResult(success=False, entity_id=device.entity_id, action=action,
                                   error=f"{self.friendly_name} can't control devices")
