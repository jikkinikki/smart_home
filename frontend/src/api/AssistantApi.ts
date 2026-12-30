import type { AssistantAction, AssistantAnswer, AssistantDevice, CommandArg } from "@/types/Assistant";

const BASE_URL = "/api/api/assistant";

// Like apiRequest, but the error includes the backend's reason (e.g. "No OpenRouter API key"),
// which is the point of the assistant debugger
async function assistantRequest<T>(method: "GET" | "POST", endpoint: string, data?: unknown): Promise<T> {

    const response = await fetch(`${BASE_URL}/${endpoint}`, {
        method,
        headers: { "Content-Type": "application/json" },
        ...(data !== undefined && { body: JSON.stringify(data) })
    });

    if (!response.ok) {

        const body = await response.json().catch(() => undefined);
        const detail = typeof body?.detail == "string" ? body.detail : JSON.stringify(body?.detail ?? "");

        throw new Error(`${response.status}${detail ? `: ${detail}` : ""}`);
    }

    return response.json() as Promise<T>;
}

// What the user said in text -> the commands the assistant ran and its reply
export function askAssistant(text: string): Promise<AssistantAnswer> {

    return assistantRequest("POST", "command", { text });
}

// The devices exactly as the assistant gets them
export function getAssistantHome(): Promise<AssistantDevice[]> {

    return assistantRequest("GET", "home");
}

// Runs one command on one device without the AI
export function runDeviceCommand(deviceId: string, command: string, args: CommandArg[]): Promise<AssistantAction> {

    return assistantRequest("POST", "run", { device_id: deviceId, command, args });
}

// Where to stream the microphone to, for the backend's wake word listener (backend/py/api/wake_word.py)
export function getWakeWordSocketUrl(sampleRate: number, sensitivity?: number): string {

    const protocol = location.protocol == "https:" ? "wss" : "ws";
    const query = new URLSearchParams({ sample_rate: String(sampleRate) });

    if (sensitivity !== undefined)
        query.set("sensitivity", String(sensitivity));

    return `${protocol}://${location.host}${BASE_URL}/listen?${query}`;
}
