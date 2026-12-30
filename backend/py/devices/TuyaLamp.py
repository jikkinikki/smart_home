import tinytuya
import devices.Device as Device
import devices.Lamp as Lamp

class TuyaLamp(Device.Device, Lamp.Lamp):
    def __init__(self, hasRGB: bool):
        super().__init__()

        # Device.__init__ doesn't call Lamp.__init__, so this isn't set otherwise (same as InnrLamp)
        self._isOn = False
        self._hasRGB = hasRGB
        self._hasTemperature = True
        self.tuya_connection_timeout = 3

    def load_device(self, jsonData: dict):

        super().load_device(jsonData)

        self._tuyaData = jsonData

        self.tuyaDevice = tinytuya.BulbDevice(
            dev_id=jsonData["dev_id"],
            address=jsonData["address"],
            local_key=jsonData["local_key"],
            version=jsonData["version"],
            connection_timeout=self.tuya_connection_timeout,
            )

        self.tuyaDevice.set_socketPersistent(True)
        self._is_ready = True

    def close(self):
        super().close()

        # The socket is kept open (persistent), so close it before connecting again
        if hasattr(self, "tuyaDevice"):
            self.tuyaDevice.close()

    def get_state(self):
        state = self.tuyaDevice.state()

        if "Error" in state:
            raise RuntimeError(state["Error"])

        # In colour mode the brightness is the colour's value (HSV), not the white brightness
        if state.get("mode") == "colour":
            brightness = self.tuyaDevice.colour_hsv(state=state)[2] * 100
        else:
            brightness = self.tuyaDevice.get_brightness_percentage(state=state)

        return {
            "power": state.get("is_on"),
            "brightness": round(brightness),
            "temperature": round(self.tuyaDevice.get_colourtemp_percentage(state=state)) if self._hasTemperature else None,
            "color": list(self.tuyaDevice.colour_rgb(state=state)) if self._hasRGB else None,
            # Tuya also has "scene" and "music", which are neither
            "mode": {"white": "temperature", "colour": "color"}.get(state.get("mode")),
        }

    def turn_on(self, nowait: bool = False):
        super().turn_on(nowait=nowait)

        return self.tuyaDevice.turn_on(nowait=nowait)

    def turn_off(self, nowait: bool = False):
        super().turn_off(nowait=nowait)

        return self.tuyaDevice.turn_off(nowait=nowait)

    def toggle(self, nowait: bool = False):
        super().toggle(nowait=nowait)

        # Tuya has no toggle, so it's the opposite of what the lamp is now
        state = self.tuyaDevice.state()
        if "Error" in state:
            raise RuntimeError(state["Error"])

        if state.get("is_on"):
            return self.tuyaDevice.turn_off(nowait=nowait)

        return self.tuyaDevice.turn_on(nowait=nowait)

    def set_brightness(self, brightness: int, nowait: bool = False):

        if not super().set_brightness(brightness, nowait=nowait):
            return False;

        # Same as tinytuya's set_brightness_percentage, but without sending switch=True,
        # so a lamp that is off stays off
        bulb = self.tuyaDevice
        if not bulb.bulb_configured:
            bulb.detect_bulb(nowait=nowait)

        value = int(bulb.dpset["value_max"] * brightness // 100)
        if value < bulb.dpset["value_min"]:
            return bulb.turn_off(nowait=nowait)

        state = bulb.state()
        if "Error" in state:
            raise RuntimeError(state["Error"])

        if state.get("mode") == bulb.DPS_MODE_COLOUR:
            hue, saturation, _ = bulb.colour_hsv(state=state)
            colour = bulb.hsv_to_hexvalue(hue, saturation, value / bulb.dpset["value_max"], bulb.dpset["value_hexformat"])
            return bulb.set_value(bulb.dpset["colour"], colour, nowait=nowait)
        else:
            return bulb.set_multiple_values({
                bulb.dpset["brightness"]: value,
                bulb.dpset["mode"]: bulb.DPS_MODE_WHITE,
            }, nowait=nowait)

    def set_temperature(self, temperature: int, nowait: bool = False):

        if not super().set_temperature(temperature, nowait=nowait):
            return False;

        return self.tuyaDevice.set_colourtemp_percentage(temperature, nowait=nowait)

    def set_color(self, color: tuple[int, int, int], nowait: bool = False):
        if not super().set_color(color, nowait=nowait):
            return False;

        return self.tuyaDevice.set_colour(color[0], color[1], color[2], nowait=nowait)