"""
The devices' current values (power, brightness, ...), read in the background and kept in memory,
so a request never waits for a device.

    device_states = DeviceStates(device_handler)
    device_states.start()                        # reads every device now, then every few seconds
    device_states.is_connected(device)           # whether it can be used right now
    device_states.get(["a4:c1:38:9e:4e:72:45:7b"])  # [{"id", "power", "brightness", "temperature", "color", "mode", "connected"}]
    device_states.remember(device, {"brightness": 40})  # after a value was sent to the device

A device that hasn't answered yet, didn't answer, or takes longer than READ_TIME_LIMIT_SECONDS
counts as not connected: it isn't sent to the frontend and commands to it are skipped,
until a later read works. A device that doesn't answer keeps its last known values.
"""

import threading
import time

from config.settings import DEVICE_STATE_REFRESH_SECONDS

UNKNOWN_STATE = {"power": None, "brightness": None, "temperature": None, "color": None, "mode": None}

# A read still going after this long counts as not connected
READ_TIME_LIMIT_SECONDS = 10


class DeviceStates:
    def __init__(self, device_handler, refresh_seconds: float = DEVICE_STATE_REFRESH_SECONDS):
        self.device_handler = device_handler
        self.refresh_seconds = refresh_seconds
        self._states: dict[str, dict] = {}  # device id -> state
        self._connected: dict[str, bool] = {}  # device id -> whether the last read worked
        self._read_started: dict[str, float] = {}  # device id -> when its read in progress started
        self._lock = threading.Lock()

    def start(self):
        threading.Thread(target=self._refresh_forever, daemon=True).start()

    def _refresh_forever(self):
        self.device_handler.wait_until_loaded()

        while True:
            for device in self._shown_devices():
                self._start_read(device)
            time.sleep(self.refresh_seconds)

    def _shown_devices(self, ids: list[str] | None = None) -> list:
        devices = [device for device in self.device_handler.getAllDevices() if not device.hidden]

        if ids is not None:
            devices = [device for device in devices if device.id in ids]

        return devices

    def _start_read(self, device):
        """Read the device in its own thread, so a slow one doesn't hold up the rest.
        Skipped while its previous read is still going."""
        if not getattr(device, "get_state", None):
            return

        with self._lock:
            if device.id in self._read_started:
                return
            self._read_started[device.id] = time.time()

        threading.Thread(target=self._read_device, args=(device,), daemon=True).start()

    def _read_device(self, device):
        try:
            # Saved while holding the lock, so a read that started before a command
            # can't overwrite the value the command remembered
            with device.connection_lock:
                try:
                    state = device.get_state()
                    connected = True
                except Exception as exc:
                    print(f"Couldn't read the state of {device.get_device_name() or device.id}: {exc.__class__.__name__}: {exc}")
                    state = None
                    connected = False

                with self._lock:
                    self._connected[device.id] = connected
                    if state is not None:
                        self._states[device.id] = state
        finally:
            with self._lock:
                self._read_started.pop(device.id, None)

    def get(self, ids: list[str] | None = None) -> list[dict]:
        """The values of the shown devices (ids = only these) that have been read. Never waits for a device.
        connected: whether it can be used right now (see is_connected)."""
        devices = self._shown_devices(ids)

        with self._lock:
            return [
                {"id": device.id, **self._states.get(device.id, UNKNOWN_STATE), "connected": self._is_connected(device.id)}
                for device in devices
                if device.id in self._connected
            ]

    def is_connected(self, device) -> bool:
        """Its last read worked, and the read in progress (if any) hasn't run past READ_TIME_LIMIT_SECONDS."""
        with self._lock:
            return self._is_connected(device.id)

    def _is_connected(self, device_id: str) -> bool:
        # Call while holding self._lock
        started = self._read_started.get(device_id)
        if started is not None and time.time() - started > READ_TIME_LIMIT_SECONDS:
            return False

        return self._connected.get(device_id) is True

    def mark_disconnected(self, device):
        """A command to it failed. The background refresh marks it connected again once it answers."""
        with self._lock:
            self._connected[device.id] = False

    def remember(self, device, values: dict):
        """Values that were just sent to the device, e.g. {"brightness": 40, "color": [255, 0, 0]}."""
        with self._lock:
            state = self._states.setdefault(device.id, dict(UNKNOWN_STATE))
            state.update(values)

            # Color is sent after temperature, so it's the one the lamp ends up showing
            if "color" in values:
                state["mode"] = "color"
            elif "temperature" in values:
                state["mode"] = "temperature"
