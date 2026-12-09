import { apiRequest } from "./ApiClient";
import type { AssistantSettings } from "@/types/AssistantSettings";

export function getAssistantSettings(): Promise<AssistantSettings> {

    return apiRequest<AssistantSettings>("GET", "api/assistant-settings");
}

// Returns the settings as saved (e.g. the wake word in lower case)
export function saveAssistantSettings(settings: AssistantSettings): Promise<AssistantSettings> {

    return apiRequest<AssistantSettings>("PUT", "api/assistant-settings", settings);
}
