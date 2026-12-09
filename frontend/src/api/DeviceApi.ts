import { apiRequest } from "./ApiClient";
import type { Device, LightMode } from "@/types/Device";

export function getDevices(): Promise<Device[]> {

    return apiRequest<Device[]>("GET", "api/devices");
}

// The values read from a device. null = the device doesn't have it or didn't answer.
export interface DeviceState {

    id: string,
    power: boolean | null,
    brightness: number | null,
    temperature: number | null,
    color: [number, number, number] | null,
    mode: LightMode | null,
    connected: boolean | null  // whether the device answered the last time it was read, null = not read yet
}

// Asks the devices themselves, so it can take a few seconds
export function getDevicesState(ids: string[]): Promise<DeviceState[]> {

    const query = new URLSearchParams(ids.map(id => ["ids", id]));
    return apiRequest<DeviceState[]>("GET", `api/devices/state?${query}`);
}

// A device id plus only the values that should change
export type DeviceUpdate = Pick<Device, "id"> & Partial<Pick<Device, "isOn" | "brightness" | "temperature" | "color">>;

// Values left undefined are not sent, so the device keeps its current value

let lastUpdate = 0;
const waitTime = 100;
const waiting = new Map<string, DeviceUpdate>();
let delayedFunc: null | ReturnType<typeof setTimeout> = null;
let failedHandler: (ids: string[]) => void = () => {};

// onFailed gets the ids of the devices where a value didn't go through
export function setDevicesValues(devices: DeviceUpdate[], onFailed?: (ids: string[]) => void): void {

    if (onFailed)
        failedHandler = onFailed;

    // Merge into pending updates so different values for the same device aren't lost
    for (const device of devices) {
        waiting.set(device.id, { ...waiting.get(device.id), ...device });
    }

    const deltaTime = Date.now() - lastUpdate;

    if (deltaTime < waitTime) {

        if (delayedFunc == null)
            delayedFunc = setTimeout(() => {
                delayedFunc = null;
                setDevicesValues([]);
            }, waitTime - deltaTime);

        return;
    }

    lastUpdate = Date.now();

    const body = [...waiting.values()].map(device => ({
        id: device.id,
        power: device.isOn,
        brightness: device.brightness,
        temperature: device.temperature,
        color: device.color,
    }));

    waiting.clear();

    if (body.length > 0)
        sendDevicesValues(body);
}

interface DevicesValuesResponse {

    results: { id: string, results: Record<string, boolean> }[],
    missing: string[]
}

async function sendDevicesValues(body: { id: string }[]) {

    try {
        const response = await apiRequest<DevicesValuesResponse>("PATCH", "api/devices", body);

        const failed = response.results
            .filter(device => Object.values(device.results).includes(false))
            .map(device => device.id);

        failed.push(...response.missing);

        if (failed.length > 0)
            failedHandler(failed);
    }
    catch {
        failedHandler(body.map(device => device.id));
    }
}
