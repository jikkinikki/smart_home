<script lang="ts" setup>

import { computed, onMounted, ref, watch } from 'vue';
import LabeledSlider from '@/components/LabeledSlider.vue';
import WakeWordMonitor from '@/components/WakeWordMonitor.vue';
import { useAssistantSettings } from '@/composables/useAssistantSettings';
import { useWakeWord } from '@/composables/useWakeWord';
import { toCleanPhrase } from '@/utils/keywordTokens';

const { wakeWord, sensitivity, error: settingsError, loadSettings, saveWakeWord } = useAssistantSettings();

// Listens here too, so the wake word and sensitivity can be tried out while setting them up
const {
    status,
    errorMessage,
    wakeWordTokens,
    wakeWordError,
    isWakeWordHeard,
    microphoneLevel,
    findWakeWordProblem,
    startListening
} = useWakeWord({ wakeWord, sensitivity });

const newWakeWord = ref('');
const newWakeWordProblem = ref<string>();
const isSaving = ref(false);

const hasChanged = computed(() => toCleanPhrase(newWakeWord.value) != '' && toCleanPhrase(newWakeWord.value) != wakeWord.value);

// Fill in the saved wake word once it has loaded
watch(wakeWord, saved => {

    if (saved !== undefined && !newWakeWord.value)
        newWakeWord.value = saved;
});

async function save() {

    newWakeWordProblem.value = await findWakeWordProblem(newWakeWord.value);

    if (newWakeWordProblem.value)
        return;

    isSaving.value = true;

    if (await saveWakeWord(toCleanPhrase(newWakeWord.value)))
        newWakeWord.value = wakeWord.value ?? '';

    isSaving.value = false;
}

onMounted(loadSettings);

</script>

<template>

    <div class="dynamic-wrapper">

        <h1>Assistant settings</h1>

        <section class="wake-word-settings">

            <h2>Wake word</h2>

            <p class="hint">Any phrase works, e.g. "hey nikki". Pick 2 or more words that don't come up in everyday speech.</p>

            <form class="wake-word-form" @submit.prevent="save">
                <input v-model="newWakeWord" placeholder="Wake word" :disabled="wakeWord === undefined || isSaving">
                <button type="submit" :disabled="!hasChanged || isSaving">Save</button>
            </form>

            <p v-if="newWakeWordProblem" class="error-message">{{ newWakeWordProblem }}</p>
            <p v-if="settingsError" class="error-message">{{ settingsError }}</p>

            <p v-if="wakeWordTokens" class="hint">The model listens for: {{ wakeWordTokens }}</p>

            <LabeledSlider v-model="sensitivity" class="sensitivity-slider" label="Sensitivity"></LabeledSlider>

            <p class="hint">
                Higher only reacts when it's very sure it heard the wake word. Lower reacts more easily, but also goes
                off by mistake more often. Saved in this browser, since it depends on the device's microphone.
            </p>

            <h3>Try it</h3>

            <WakeWordMonitor :status="status" :errorMessage="errorMessage" :wakeWordError="wakeWordError"
                :wakeWord="wakeWord" :isWakeWordHeard="isWakeWordHeard" :microphoneLevel="microphoneLevel"
                @retry="startListening"></WakeWordMonitor>

        </section>

    </div>

</template>

<style lang="scss" scoped>
.wake-word-settings {

    display: flex;
    flex-direction: column;
    gap: 12px;

    margin-bottom: 50px;
}

h2 {

    text-transform: uppercase;
    margin-bottom: 0px;
}

h3 {

    margin: 20px 0px 0px 0px;
}

p {

    margin: 0px;
}

.hint {

    color: var(--text-placeholder);
}

.error-message {

    color: var(--text-error);
}

.wake-word-form {

    display: flex;
    gap: 4px;

    input {

        flex: 1;
        min-width: 0;
    }

    button {

        padding: 6px 12px;
    }

    button:disabled {

        opacity: 0.6;
    }
}

// Same look as the brightness slider
.sensitivity-slider :deep(input) {

    &::-webkit-slider-runnable-track {

        // Filled up to the current value, empty after it
        background: linear-gradient(90deg, var(--slider-fill) var(--fill-end), var(--surface-light) var(--fill-end));
    }

    &::-webkit-slider-thumb {

        background-color: rgba(0, 0, 0, 0);
        border: none;
    }
}
</style>
