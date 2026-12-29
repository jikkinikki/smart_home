import { getAssistantSettings, saveAssistantSettings } from '@/api/AssistantSettingsApi';
import type { AssistantSettings } from '@/types/AssistantSettings';
import { computed, ref } from 'vue';

// Shown until the saved sensitivity has loaded
const DEFAULT_SENSITIVITY = 10;
// The slider changes on every step, so save once it stops moving
const SENSITIVITY_SAVE_DELAY_MS = 500;

// The assistant's settings, saved in the backend so every device uses the same ones
export function useAssistantSettings() {

    // undefined until loaded from the backend
    const wakeWord = ref<string>();
    const savedSensitivity = ref(DEFAULT_SENSITIVITY);

    const error = ref<string | null>(null);

    let sensitivitySaveTimer: ReturnType<typeof setTimeout> | undefined;

    // 1-100 %. Higher only reacts when the model is very sure it heard the wake word,
    // lower reacts more easily but also by mistake. Changing it saves it.
    const sensitivity = computed({
        get: () => savedSensitivity.value,
        set: value => {

            savedSensitivity.value = value;

            clearTimeout(sensitivitySaveTimer);
            sensitivitySaveTimer = setTimeout(() => saveSettings('sensitivity'), SENSITIVITY_SAVE_DELAY_MS);
        }
    });

    function showSettings(settings: AssistantSettings) {

        wakeWord.value = settings.wake_word;
        savedSensitivity.value = settings.wake_word_sensitivity;
    }

    async function loadSettings() {

        try {
            showSettings(await getAssistantSettings());
            error.value = null;
        }
        catch (e) {
            error.value = `Couldn't load the assistant settings (${e instanceof Error ? e.message : String(e)})`;
        }
    }

    // Returns false if it couldn't be saved, error says why
    async function saveSettings(what: string, phrase = wakeWord.value) {

        // Not loaded yet, saving now would overwrite the saved wake word
        if (phrase === undefined)
            return false;

        try {
            const saved = await saveAssistantSettings({ wake_word: phrase, wake_word_sensitivity: savedSensitivity.value });
            // Not the sensitivity: the slider may have moved on while saving
            wakeWord.value = saved.wake_word;
            error.value = null;
            return true;
        }
        catch (e) {
            error.value = `Couldn't save the ${what} (${e instanceof Error ? e.message : String(e)})`;
            return false;
        }
    }

    function saveWakeWord(phrase: string) {

        return saveSettings('wake word', phrase);
    }

    return {
        wakeWord,
        sensitivity,
        error,
        loadSettings,
        saveWakeWord
    };
}
