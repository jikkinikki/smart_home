import { getAssistantSettings, saveAssistantSettings } from '@/api/AssistantSettingsApi';
import { ref } from 'vue';
import { useBrowserSetting } from './useBrowserSetting';

// 1-100 %. Higher only reacts when the model is very sure it heard the wake word,
// lower reacts more easily but also by mistake.
const DEFAULT_SENSITIVITY = 10;

function isSensitivity(value: unknown): value is number {

    return typeof value == 'number' && Number.isInteger(value) && value >= 1 && value <= 100;
}

// The assistant's settings. The wake word is saved in the backend, so every device listens for the same one.
// The sensitivity is saved in this browser, since how easily the wake word is heard depends on the device's microphone.
export function useAssistantSettings() {

    // undefined until loaded from the backend
    const wakeWord = ref<string>();
    const sensitivity = useBrowserSetting('wakeWordSensitivity', DEFAULT_SENSITIVITY, isSensitivity);

    const error = ref<string | null>(null);

    async function loadSettings() {

        try {
            wakeWord.value = (await getAssistantSettings()).wake_word;
            error.value = null;
        }
        catch (e) {
            error.value = `Couldn't load the assistant settings (${e instanceof Error ? e.message : String(e)})`;
        }
    }

    // Returns false if it couldn't be saved, error says why
    async function saveWakeWord(phrase: string) {

        try {
            wakeWord.value = (await saveAssistantSettings({ wake_word: phrase })).wake_word;
            error.value = null;
            return true;
        }
        catch (e) {
            error.value = `Couldn't save the wake word (${e instanceof Error ? e.message : String(e)})`;
            return false;
        }
    }

    return {
        wakeWord,
        sensitivity,
        error,
        loadSettings,
        saveWakeWord
    };
}
