<script lang="ts" setup>

import { computed, onMounted, watch } from 'vue';
import { RouterLink } from 'vue-router';
import AssistantAnswerCard from '@/components/AssistantAnswerCard.vue';
import WakeWordMonitor from '@/components/WakeWordMonitor.vue';
import { useAssistantSettings } from '@/composables/useAssistantSettings';
import { useServerAssistant } from '@/composables/useServerAssistant';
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

// The wake word is heard here in the browser, the command is recorded, understood and answered by the backend
const serverAssistant = useServerAssistant();
const { status: serverStatus, state: serverState, answers } = serverAssistant;

watch(() => heardHistory.value[0]?.time, heardAt => {

    if (heardAt)
        serverAssistant.listenNow();
});

const commandStatusText = computed(() => {

    switch (serverStatus.value) {
        case 'stopped':
        case 'connecting': return 'Connecting to the assistant…';
        case 'waiting-for-click': return 'Click anywhere to start';
        case 'error': return 'Not connected to the assistant';
    }

    return {
        listening: wakeWord.value ? `Say "${toDisplayName(wakeWord.value)}" and then your command` : 'Ready',
        recording: 'Listening to your command…',
        thinking: 'Thinking…'
    }[serverState.value];
});

// hey jarvis -> Hey Jarvis
function toDisplayName(phrase: string) {

    return phrase.split(' ').map(word => word[0]?.toUpperCase() + word.slice(1)).join(' ');
}

onMounted(() => {

    loadSettings();
    serverAssistant.start({ detectWakeWord: false });
});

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

            <section class="commands">

                <div class="command-status" :class="[serverStatus, serverState]">
                    <span class="status-dot"></span>
                    <span>{{ commandStatusText }}</span>
                </div>

                <p v-if="serverAssistant.errorMessage.value" class="error-message">{{ serverAssistant.errorMessage.value }}</p>

                <button v-if="serverStatus == 'error'" @click="serverAssistant.start({ detectWakeWord: false })">Try again</button>

                <AssistantAnswerCard v-for="timed in answers" :key="timed.time.getTime()" :said="timed.answer.heard"
                    :time="timed.time" :answer="timed.answer"></AssistantAnswerCard>

            </section>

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

.commands {

    display: flex;
    flex-direction: column;
    gap: 10px;
    margin-top: 10px;
}

.command-status {

    display: flex;
    align-items: center;
    gap: 8px;

    color: var(--text-h3);

    .status-dot {

        width: 10px;
        height: 10px;
        border-radius: 50%;

        background-color: var(--text-placeholder);
    }

    &.connected.listening .status-dot {
        background-color: var(--success);
    }

    &.connected.recording .status-dot, &.connected.thinking .status-dot {
        background-color: var(--accent);
    }

    &.error .status-dot {
        background-color: var(--text-error);
    }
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
