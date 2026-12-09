// The assistant's settings saved in the backend (GET /assistant-settings), the same on every device
export interface AssistantSettings {

    // The phrase that makes the assistant start listening, e.g. "hey jarvis"
    wake_word: string
}
