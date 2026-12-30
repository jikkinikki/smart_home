import devices.device_command as device_command
from devices.device_command import Command, Param


class Lamp():

    def __init__(self):
        self._isOn = False
        self._hasRGB = False
        self._hasTemperature = False
        self.allow_auto_updates = True

    def set_allow_auto_updates(self, allow: bool):
        self.allow_auto_updates = allow

    # What can be changed on this lamp. Names match the PATCH /devices fields.
    def get_capabilities(self) -> list[str]:
        capabilities = ["power", "brightness"]

        if self._hasTemperature:
            capabilities.append("temperature")

        if self._hasRGB:
            capabilities.append("color")

        return capabilities

    # The lamp's current values, read from the lamp, in the same units as the setters:
    # {"power": bool, "brightness": 0-100, "temperature": 0-100, "color": [r, g, b],
    #  "mode": "temperature" | "color" (which of the two the lamp is showing)}.
    # A value is None when the lamp doesn't have it. None for all = can't be read.
    def get_state(self) -> dict | None:
        return None

    # The commands run_command knows, see devices/device_command.py. Only the ones this lamp supports.
    # A lamp type with more commands adds them to super().get_commands().
    def get_commands(self) -> dict[str, Command]:
        commands = {
            "turn on": Command(self.turn_on),
            "turn off": Command(self.turn_off),
            "toggle": Command(self.toggle),
            "set brightness": Command(self.set_brightness, [Param("brightness", int, 0, 100, "percent")]),
        }

        if self._hasTemperature:
            commands["set temperature"] = Command(
                self.set_temperature,
                [Param("temperature", int, 0, 100, "0 = warmest (yellow), 100 = coolest (blue-white)")],
            )

        if self._hasRGB:
            commands["set color"] = Command(
                lambda red, green, blue: self.set_color((red, green, blue)),
                [Param("red", int, 0, 255), Param("green", int, 0, 255), Param("blue", int, 0, 255)],
            )

        return commands

    # Runs a command by name, e.g. run_command("turn on"). False if the name or the arguments don't match
    # a command, True once it has run (whether the lamp did it isn't checked).
    def run_command(self, text: str, *args) -> bool:
        return device_command.run_command(self.get_commands(), text, args)

    def describe_commands(self) -> dict[str, list[dict]]:
        return device_command.describe_commands(self.get_commands())

    def turn_on(self, nowait: bool = False):

        self.allow_auto_updates = False

        if self._isOn:
            return;

    def turn_off(self, nowait: bool = False):

        self.allow_auto_updates = False

        if not self._isOn:
            return;

    def toggle(self, nowait: bool = False):
        self.allow_auto_updates = False

    def set_brightness(self, brightness: int, nowait: bool = False):
        if brightness < 0 or brightness > 100:
            print("Brightness must be between 0 and 100. Brightness: ", brightness);
            return False;

        self.allow_auto_updates = False

        return True;

    def set_temperature(self, temperature: int, nowait: bool = False):

        if not self._hasTemperature:
            print("Device does not support temperature");
            return False;

        if temperature < 0 or temperature > 100:
            print("Temperature must be between 0 and 100. Temperature: ", temperature);
            return False;

        self.allow_auto_updates = False

        return True;

    def set_color(self, color: tuple[int, int, int], nowait: bool = False):
        if not self._hasRGB:
            print("Device does not support color");
            return False;

        if color[0] < 0 or color[0] > 255 or color[1] < 0 or color[1] > 255 or color[2] < 0 or color[2] > 255:
            print("Color must be between 0 and 255. Color: ", color);
            return False;

        self.allow_auto_updates = False

        return True;
