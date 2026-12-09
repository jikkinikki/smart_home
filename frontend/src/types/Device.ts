import type { Vertical } from "./DbDevice";

// What a device can do. Names match the backend's PATCH /devices fields.
export type Capability = "power" | "brightness" | "temperature" | "color";

export interface Device {

    id: string,
    name: string,
    type: string,
    capabilities: Capability[],
    room_id?: number | null,  // null = not in a room (see GET /rooms)
    vertical?: Vertical | null,  // null = not set

    isOn?: boolean,
    brightness?: number,
    temperature?: number,
    color?: [number, number, number],
    mode?: LightMode,
    isConnected?: boolean  // false = the device didn't answer the last time it was read
}

// Which of the two the lamp is showing: its white temperature or a color
export type LightMode = "temperature" | "color";

export function hasCapability(device: Device, capability: Capability): boolean {

    return device.capabilities.includes(capability);
}

export function canToggle(device: Device): boolean {

    return hasCapability(device, "power");
}
