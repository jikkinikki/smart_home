<script lang="ts" setup>

import { computed, onMounted, ref, watch } from 'vue';
import AssistantAnswerCard from '@/components/AssistantAnswerCard.vue';
import LabeledSlider from '@/components/LabeledSlider.vue';
import { askAssistant, getAssistantHome, runDeviceCommand, speakText } from '@/api/AssistantApi';
import { useServerAssistant } from '@/composables/useServerAssistant';
import type { AssistantAction, AssistantAnswer, AssistantDevice, CommandArg, CommandParam } from '@/types/Assistant';

// For trying the assistant by hand: text commands, single device commands, voice commands through the backend,
// and the home exactly as the assistant sees it

interface Exchange {
    time: Date;
    text: string;
    seconds?: number;
    answer?: AssistantAnswer;
    error?: string;
}

const EXCHANGE_HISTORY_LENGTH = 20;

// ---------- the home ----------

const home = ref<AssistantDevice[]>([]);
const homeError = ref('');
const isLoadingHome = ref(false);

async function loadHome() {

    isLoadingHome.value = true;

    try {
        home.value = await getAssistantHome();
        homeError.value = '';
    }
    catch (error) {
        homeError.value = `Couldn't load the devices (${toMessage(error)})`;
    }

    isLoadingHome.value = false;
}

// ---------- asking in text ----------

const text = ref('');
const isAsking = ref(false);
const exchanges = ref<Exchange[]>([]);

async function ask() {

    const asked = text.value.trim();

    if (!asked || isAsking.value)
        return;

    isAsking.value = true;

    const exchange: Exchange = { time: new Date(), text: asked };
    const started = performance.now();

    try {
        exchange.answer = await askAssistant(asked);
        text.value = '';
    }
    catch (error) {
        exchange.error = toMessage(error);
    }

    exchange.seconds = (performance.now() - started) / 1000;

    exchanges.value.unshift(exchange);
    exchanges.value.length = Math.min(exchanges.value.length, EXCHANGE_HISTORY_LENGTH);

    isAsking.value = false;
}

const speakingError = ref('');

async function playReply(answer: AssistantAnswer) {

    speakingError.value = '';

    try {
        serverAssistant.playReply(await speakText(answer.reply, answer.voice));
    }
    catch (error) {
        speakingError.value = `Couldn't speak the reply (${toMessage(error)})`;
    }
}

// ---------- one command by hand ----------

const selectedDeviceId = ref('');
const selectedCommand = ref('');
const commandArgs = ref<CommandArg[]>([]);
const commandResult = ref<AssistantAction>();
const commandError = ref('');

const selectedDevice = computed(() => home.value.find(device => device.id == selectedDeviceId.value));
const selectedParams = computed<CommandParam[]>(() => selectedDevice.value?.commands[selectedCommand.value] ?? []);

watch(selectedDevice, device => {

    if (device && !(selectedCommand.value in device.commands))
        selectedCommand.value = Object.keys(device.commands)[0] ?? '';
});

// Every argument starts at its lowest allowed value
watch(selectedParams, params => {

    commandArgs.value = params.map(param => param.type == 'bool' ? false : param.type == 'str' ? '' : param.min ?? 0);
});

async function runCommand() {

    commandResult.value = undefined;
    commandError.value = '';

    try {
        commandResult.value = await runDeviceCommand(selectedDeviceId.value, selectedCommand.value, commandArgs.value);
    }
    catch (error) {
        commandError.value = toMessage(error);
    }
}

// ---------- voice commands through the backend ----------

const serverAssistant = useServerAssistant();
const { status: serverStatus, state: serverState } = serverAssistant;
const useOwnSensitivity = ref(false);
const ownSensitivity = ref(25);

const isStreaming = computed(() => serverStatus.value != 'stopped' && serverStatus.value != 'error');

function startStreaming() {

    serverAssistant.start({ sensitivity: useOwnSensitivity.value ? ownSensitivity.value : undefined });
}

const serverStatusText = computed(() => {

    switch (serverStatus.value) {
        case 'stopped': return 'Not streaming';
        case 'connecting': return 'Connecting…';
        case 'waiting-for-click': return 'Click anywhere to start the microphone';
        case 'error': return 'Stopped';
    }

    return {
        listening: 'Waiting for the wake word',
        recording: 'Recording the command, stops when you pause',
        thinking: 'Working out the answer…'
    }[serverState.value];
});

// ---------- helpers ----------

function toMessage(error: unknown) {

    return error instanceof Error ? error.message : String(error);
}

function formatState(state: Record<string, unknown>) {

    return Object.entries(state)
        .filter(([, value]) => value !== null)
        .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : value}`)
        .join(' · ');
}

function formatParams(params: CommandParam[]) {

    return params.map(param => `${param.name} ${param.min ?? ''}–${param.max ?? ''}`).join(', ');
}

onMounted(loadHome);

</script>

<template>

    <div class="dynamic-wrapper">

        <h1>Assistant debugger</h1>

        <!-- Asking in text -->
        <section class="panel">

            <h2>Ask the assistant</h2>
            <p class="hint">Sent to the AI with every connected device, like a voice command after speech-to-text.</p>

            <form class="row" @submit.prevent="ask">
                <input v-model="text" placeholder="e.g. turn on all the lamps in the living room" :disabled="isAsking">
                <button type="submit" :disabled="!text.trim() || isAsking">{{ isAsking ? 'Thinking…' : 'Send' }}</button>
            </form>

            <p v-if="speakingError" class="error-message">{{ speakingError }}</p>

            <AssistantAnswerCard v-for="exchange in exchanges" :key="exchange.time.getTime()" :said="exchange.text"
                :time="exchange.time" :answer="exchange.answer" :seconds="exchange.seconds" :error="exchange.error">

                <div v-if="exchange.answer" class="row">
                    <button v-if="exchange.answer.reply" @click="playReply(exchange.answer)">Play reply</button>
                    <details>
                        <summary class="hint">Raw answer</summary>
                        <pre>{{ JSON.stringify(exchange.answer, null, 2) }}</pre>
                    </details>
                </div>

            </AssistantAnswerCard>

        </section>

        <!-- One command by hand -->
        <section class="panel">

            <h2>Run a command</h2>
            <p class="hint">Runs one command on one device without the AI, the same way the assistant's commands run.</p>

            <div class="row">

                <select v-model="selectedDeviceId">
                    <option value="" disabled>Device</option>
                    <option v-for="device in home" :key="device.id" :value="device.id">
                        {{ device.name }}{{ device.room ? ` (${device.room})` : '' }}
                    </option>
                </select>

                <select v-model="selectedCommand" :disabled="!selectedDevice">
                    <option v-for="(params, name) in selectedDevice?.commands" :key="name" :value="name">{{ name }}</option>
                </select>

            </div>

            <div v-if="selectedParams.length" class="row">

                <label v-for="(param, index) in selectedParams" :key="param.name" class="arg" :title="param.description">

                    <span class="hint">{{ param.name }}<template v-if="param.min !== undefined"> ({{ param.min }}–{{ param.max }})</template></span>

                    <input v-if="param.type == 'bool'" v-model="commandArgs[index]" type="checkbox">
                    <input v-else-if="param.type == 'str'" v-model="commandArgs[index]">
                    <input v-else v-model.number="commandArgs[index]" type="number" :step="param.type == 'float' ? 'any' : 1">

                </label>

            </div>

            <div class="row">
                <button :disabled="!selectedDevice || !selectedCommand" @click="runCommand">Run</button>
                <span v-if="commandResult" :class="commandResult.ran ? 'success-message' : 'error-message'">
                    {{ commandResult.ran ? 'Ran' : 'Didn\'t run (unknown command, arguments out of range, or not connected)' }}
                </span>
                <span v-if="commandError" class="error-message">{{ commandError }}</span>
            </div>

        </section>

        <!-- Voice commands through the backend -->
        <section class="panel">

            <h2>Voice on the server</h2>
            <p class="hint">
                Streams this browser's microphone to the backend, like a smart home microphone does. The backend
                listens for the wake word, records the command until you pause, and answers out loud.
            </p>

            <label class="row">
                <input v-model="useOwnSensitivity" type="checkbox" :disabled="isStreaming">
                <span>Own wake word sensitivity instead of the saved one</span>
            </label>

            <LabeledSlider v-if="useOwnSensitivity" v-model="ownSensitivity" label="Sensitivity"></LabeledSlider>

            <div class="row">

                <button v-if="!isStreaming" @click="startStreaming">Start streaming</button>
                <template v-else>
                    <button @click="serverAssistant.stop">Stop</button>
                    <button :disabled="serverStatus != 'connected' || serverState != 'listening'"
                        @click="serverAssistant.listenNow">Speak a command now</button>
                </template>

                <span class="status" :class="[serverStatus, serverState]">{{ serverStatusText }}</span>

            </div>

            <p v-if="serverAssistant.errorMessage.value" class="error-message">{{ serverAssistant.errorMessage.value }}</p>

            <div class="level-meter">
                <div class="level-meter-fill" :style="{ width: `${serverAssistant.microphoneLevel.value * 100}%` }"></div>
            </div>

            <ul v-if="serverAssistant.events.value.length" class="events">
                <li v-for="event in serverAssistant.events.value" :key="event.time.getTime()" :class="event.type">
                    <span class="hint">{{ event.time.toLocaleTimeString() }}</span>
                    <span>{{ event.type == 'wake_word_detected' ? `Heard "${event.text}"` : event.text }}</span>
                </li>
            </ul>

            <AssistantAnswerCard v-for="timed in serverAssistant.answers.value" :key="timed.time.getTime()"
                :said="timed.answer.heard" :time="timed.time" :answer="timed.answer">

                <details>
                    <summary class="hint">Raw answer</summary>
                    <pre>{{ JSON.stringify(timed.answer, null, 2) }}</pre>
                </details>

            </AssistantAnswerCard>

        </section>

        <!-- The home as the assistant sees it -->
        <section class="panel">

            <div class="row">
                <h2>What the assistant sees</h2>
                <button :disabled="isLoadingHome" @click="loadHome">Refresh</button>
            </div>

            <p class="hint">Only connected devices. States update in the background every few seconds.</p>
            <p v-if="homeError" class="error-message">{{ homeError }}</p>
            <p v-else-if="home.length == 0" class="hint">No connected devices</p>

            <article v-for="device in home" :key="device.id" class="device">
                <div class="device-head">
                    <span class="said">{{ device.name }}</span>
                    <span class="hint">{{ device.room ?? 'No room' }}</span>
                </div>
                <p class="hint">{{ formatState(device.state) }}</p>
                <p class="commands">
                    <span v-for="(params, name) in device.commands" :key="name" class="command" :title="formatParams(params)">{{ name }}</span>
                </p>
            </article>

            <details v-if="home.length">
                <summary class="hint">Raw (what's sent to the AI)</summary>
                <pre>{{ JSON.stringify(home, null, 2) }}</pre>
            </details>

        </section>

    </div>

</template>

<style lang="scss" scoped>
.panel {

    display: flex;
    flex-direction: column;
    gap: 10px;

    margin-bottom: 24px;
    padding: 14px 16px;
    border-radius: 8px;

    background-color: var(--surface);

    h2 {
        margin: 0px;
    }
}

.row {

    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;

    input:not([type="checkbox"]), select {
        flex: 1;
        min-width: 120px;
    }
}

.hint {

    margin: 0px;
    color: var(--text-placeholder);
}

.error-message {

    margin: 0px;
    color: var(--text-error);
}

.success-message {

    color: var(--success);
}

.device {

    display: flex;
    flex-direction: column;
    gap: 6px;

    padding: 10px 12px;
    border-radius: 8px;

    background-color: var(--surface-light);

    p {
        margin: 0px;
    }
}

.device-head {

    display: flex;
    justify-content: space-between;
    gap: 8px;
}

.said {

    color: var(--text-h3);
}

.events {

    display: flex;
    flex-direction: column;
    gap: 4px;

    margin: 0px;
    padding: 0px;
    list-style: none;

    li {
        display: flex;
        gap: 10px;
    }

    li.error {
        color: var(--text-error);
    }

    li.wake_word_detected {
        color: var(--success);
    }
}

.arg {

    display: flex;
    flex-direction: column;
    gap: 4px;
    flex: 1;
}

.status.connected.listening {
    color: var(--success);
}

.status.connected.recording, .status.connected.thinking {
    color: var(--accent);
}

.status.error {
    color: var(--text-error);
}

.level-meter {

    height: 6px;
    border-radius: 3px;
    overflow: hidden;

    background-color: var(--surface-light);
}

.level-meter-fill {

    height: 100%;
    background-color: var(--accent);
    transition: width 0.1s;
}

.commands {

    display: flex;
    flex-wrap: wrap;
    gap: 6px;
}

.command {

    padding: 2px 8px;
    border-radius: 10px;

    background-color: var(--surface-lighter);
}

pre {

    max-height: 300px;
    overflow: auto;
    margin: 6px 0px 0px 0px;
    font-size: 12px;
    white-space: pre-wrap;
}
</style>
