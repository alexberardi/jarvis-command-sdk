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
