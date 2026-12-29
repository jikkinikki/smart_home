// The assistant's settings saved in the backend (GET /assistant-settings), the same on every device
export interface AssistantSettings {

    // The phrase that makes the assistant start listening, e.g. "hey jarvis"
    wake_word: string

    // 1-100 %, higher only reacts when the model is very sure it heard the wake word
    wake_word_sensitivity: number
}
