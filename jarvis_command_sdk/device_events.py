"""Device events: a device manager or protocol says a device's state changed.

jarvisd records the sensors that board charts show (jarvis-server ``docs/CHART-TILES.md`` C3):
it reads them every 5 minutes, and at once when the package that owns the device says the
state changed. A package that hears changes (a push from its cloud, a local event stream) calls
:func:`device_state_changed`; one that can only poll needn't call anything.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

_log = logging.getLogger(__name__)


class DeviceEventsBackend(ABC):
    """The node runtime's side of :func:`device_state_changed`: tells jarvisd."""

    @abstractmethod
    def device_state_changed(self, entity_id: str) -> None: ...


_backend: "DeviceEventsBackend | None" = None


def set_device_events_backend(backend: "DeviceEventsBackend | None") -> None:
    """Register the node runtime's device events backend. Called once by the node runtime."""
    global _backend
    _backend = backend


def watches_states(obj: object) -> bool:
    """``obj`` (a device protocol or manager, class or instance) overrides ``watch_states``: the
    node runs it. False for one without the hook (an SDK before 0.32.0)."""
    from .device_manager import IJarvisDeviceManager
    from .device_protocol import IJarvisDeviceProtocol

    cls = obj if isinstance(obj, type) else type(obj)
    for base in (IJarvisDeviceProtocol, IJarvisDeviceManager):
        if issubclass(cls, base):
            return getattr(cls, "watch_states", None) is not getattr(base, "watch_states", None)
    return False


def device_state_changed(entity_id: str) -> None:
    """Say that the device ``entity_id`` (the id your ``collect_devices`` gave it) changed state.

    jarvisd reads the device's state at once through your ``get_state`` when a chart records
    it, and otherwise ignores the call, so calling it for every change is fine: the node
    batches calls, and jarvisd reads a device at most once a minute this way. Don't send the
    new state; ``get_state`` stays the one place it is read. Never raises; without a node
    runtime (tests, Pantry review) it does nothing.
    """
    if _backend is None or not entity_id:
        return
    try:
        _backend.device_state_changed(entity_id)
    except Exception as e:  # best effort: the 5-minute reading still comes
        _log.warning("device_state_changed %s: device events backend failed: %s", entity_id, e)
