"""Commands a device can run by name, e.g. lamp.run_command("turn on") or lamp.run_command("set brightness", 50).

A device lists its commands in get_commands(): {"turn on": Command(self.turn_on), ...}.
run_command only runs a command when the name, the number of arguments and their types and ranges all match.
"""
from dataclasses import dataclass, field
from typing import Callable


@dataclass
class Param:
    """One argument of a command, e.g. Param("brightness", int, 0, 100)."""
    name: str
    type: type  # int, float, str or bool
    min: float | None = None
    max: float | None = None
    # What the value means when the name and range don't say it, e.g. "0 = warmest, 100 = coolest"
    description: str = ""

    def accepts(self, value) -> bool:
        # True and False are ints in Python, but they aren't numbers here
        if isinstance(value, bool) != (self.type is bool):
            return False

        # A float argument takes whole numbers too
        allowed_types = (int, float) if self.type is float else self.type

        if not isinstance(value, allowed_types):
            return False

        if self.min is not None and value < self.min:
            return False

        if self.max is not None and value > self.max:
            return False

        return True

    def describe(self) -> dict:
        description = {"name": self.name, "type": self.type.__name__}

        if self.min is not None:
            description["min"] = self.min

        if self.max is not None:
            description["max"] = self.max

        if self.description:
            description["description"] = self.description

        return description


@dataclass
class Command:
    run: Callable
    params: list[Param] = field(default_factory=list)

    def accepts(self, args: tuple) -> bool:
        return len(args) == len(self.params) and all(param.accepts(arg) for param, arg in zip(self.params, args))


def to_command_name(text: str) -> str:
    """"  Turn_On " -> "turn on\""""
    return " ".join(text.lower().replace("_", " ").split())


def run_command(commands: dict[str, Command], text: str, args: tuple) -> bool:
    """Runs the command named by text. False if there's no such command or the arguments don't fit it.
    True once it has run: whether the device did what it was told isn't checked."""
    command = commands.get(to_command_name(text))

    if command is None or not command.accepts(args):
        return False

    command.run(*args)
    return True


def describe_commands(commands: dict[str, Command]) -> dict[str, list[dict]]:
    """What can be run and with which arguments, e.g. for the assistant:
    {"turn on": [], "set brightness": [{"name": "brightness", "type": "int", "min": 0, "max": 100}]}"""
    return {name: [param.describe() for param in command.params] for name, command in commands.items()}
