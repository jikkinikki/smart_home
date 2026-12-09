<script lang="ts" setup>

import { onMounted } from 'vue';
import { RouterLink } from 'vue-router';
import WakeWordMonitor from '@/components/WakeWordMonitor.vue';
import { useAssistantSettings } from '@/composables/useAssistantSettings';
import { useWakeWord } from '@/composables/useWakeWord';

const { wakeWord, sensitivity, error: settingsError, loadSettings } = useAssistantSettings();

const {
    status,
    errorMessage,
    wakeWordError,
    isWakeWordHeard,
    heardHistory,
    microphoneLevel,
    startListening
} = useWakeWord({ wakeWord, sensitivity });

// hey jarvis -> Hey Jarvis
function toDisplayName(phrase: string) {

    return phrase.split(' ').map(word => word[0]?.toUpperCase() + word.slice(1)).join(' ');
}

onMounted(loadSettings);

</script>

<template>

    <div class="dynamic-wrapper">

        <h1>Assistant</h1>

        <div class="assistant">

            <p v-if="settingsError" class="error-message">{{ settingsError }}</p>

            <WakeWordMonitor :status="status" :errorMessage="errorMessage" :wakeWordError="wakeWordError"
                :wakeWord="wakeWord" :isWakeWordHeard="isWakeWordHeard" :microphoneLevel="microphoneLevel"
                @retry="startListening"></WakeWordMonitor>

            <dl class="settings-in-use">

                <div>
                    <dt>Wake word</dt>
                    <dd>{{ wakeWord ? toDisplayName(wakeWord) : '…' }}</dd>
                </div>

                <div>
                    <dt>Sensitivity</dt>
                    <dd>{{ sensitivity }}%</dd>
                </div>

            </dl>

            <RouterLink to="/assistantSettings" class="settings-link">Change them in assistant settings</RouterLink>

            <details class="heard">

                <summary>Heard ({{ heardHistory.length }})</summary>

                <p v-if="heardHistory.length == 0">Nothing yet</p>

                <ul v-else class="heard-history">

                    <li v-for="heard in heardHistory" :key="heard.time.getTime()">
                        <span>{{ heard.time.toLocaleTimeString() }}</span>
                        <span>{{ toDisplayName(heard.phrase) }}</span>
                    </li>

                </ul>

            </details>

        </div>

    </div>

</template>

<style lang="scss" scoped>
.assistant {

    display: flex;
    flex-direction: column;
    gap: 12px;

    margin-bottom: 50px;
}

.error-message {

    color: var(--text-error);
    margin: 0px;
}

.settings-link {

    color: var(--text-placeholder);
}

.settings-in-use {

    display: flex;
    gap: 10px;
    margin: 10px 0px 0px 0px;

    > div {

        flex: 1;
        padding: 10px 12px;
        border-radius: 8px;

        background-color: var(--surface);
    }

    dt {

        color: var(--text-placeholder);
        font-weight: 200;
    }

    dd {

        margin: 4px 0px 0px 0px;
        color: var(--text-h2);
        font-size: 1.2rem;
    }
}

.heard {

    margin-top: 10px;

    summary {

        color: var(--text-h2);
        font-size: 1.2rem;
        cursor: pointer;
    }

    p {

        margin: 10px 0px 0px 0px;
    }
}

.heard-history {

    display: flex;
    flex-direction: column;
    gap: 4px;

    margin: 10px 0px 0px 0px;
    padding: 0px;
    list-style: none;

    li {

        display: flex;
        justify-content: space-between;

        padding: 6px 10px;
        border-radius: 6px;

        background-color: var(--surface);
    }
}
</style>
