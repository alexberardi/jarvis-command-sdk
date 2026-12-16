import logging

import jarvis_command_sdk
from jarvis_command_sdk import DeviceEventsBackend, device_state_changed, set_device_events_backend


class Recorder(DeviceEventsBackend):
    def __init__(self):
        self.seen = []

    def device_state_changed(self, entity_id):
        self.seen.append(entity_id)


class Broken(DeviceEventsBackend):
    def device_state_changed(self, entity_id):
        raise RuntimeError("node gone")


def teardown_function():
    set_device_events_backend(None)


def test_without_a_node_runtime_it_does_nothing():
    device_state_changed("sensor.bedroom")  # no backend: no error


def test_the_backend_hears_each_change():
    r = Recorder()
    set_device_events_backend(r)
    device_state_changed("sensor.bedroom")
    device_state_changed("climate.hall")
    device_state_changed("")  # no device: not sent
    assert r.seen == ["sensor.bedroom", "climate.hall"]


def test_a_failing_backend_never_raises(caplog):
    set_device_events_backend(Broken())
    with caplog.at_level(logging.WARNING):
        device_state_changed("sensor.bedroom")
    assert "node gone" in caplog.text


def test_exported_from_the_package():
    assert jarvis_command_sdk.device_state_changed is device_state_changed
    assert "device_state_changed" in jarvis_command_sdk.__all__


# watch_states (0.32.0, jarvis-server docs/CHART-TILES.md C17): an optional hook on protocols and
# managers; the node runs it when overridden and forwards each id as device_state_changed.

import asyncio

from jarvis_command_sdk import IJarvisDeviceManager, IJarvisDeviceProtocol, watches_states


class Manager(IJarvisDeviceManager):
    name = "m"
    friendly_name = "M"
    description = ""
    can_edit_devices = False

    async def collect_devices(self):
        return []


class Watching(Manager):
    async def watch_states(self):
        for e in ("sensor.a", "light.b"):
            yield e


class Protocol(IJarvisDeviceProtocol):
    protocol_name = "p"
    friendly_name = "P"
    supported_domains = ["light"]

    async def discover(self, timeout=5.0):
        return []

    async def control(self, ip, action, data=None, **kw):
        raise NotImplementedError

    async def get_state(self, ip, **kw):
        return None


class WatchingProtocol(Protocol):
    async def watch_states(self):
        yield "switch.c"


def test_without_the_hook_nothing_is_watched():
    assert Manager().watch_states() is None
    assert not watches_states(Manager) and not watches_states(Protocol())
    assert not watches_states(object())


def test_a_package_that_hears_changes_yields_their_ids():
    assert watches_states(Watching()) and watches_states(WatchingProtocol)

    async def drain(gen):
        return [e async for e in gen]

    assert asyncio.run(drain(Watching().watch_states())) == ["sensor.a", "light.b"]
    assert asyncio.run(drain(WatchingProtocol().watch_states())) == ["switch.c"]
