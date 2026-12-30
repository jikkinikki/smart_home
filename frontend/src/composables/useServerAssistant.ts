import { onUnmounted, ref } from 'vue';
import { getVoiceSocketUrl } from '@/api/AssistantApi';
import type { AssistantAnswer } from '@/types/Assistant';
import { MICROPHONE_PROCESSOR } from './useWakeWord';

export type ServerConnectionStatus = 'stopped' | 'connecting' | 'waiting-for-click' | 'connected' | 'error';

// What the backend is doing: waiting for the wake word, recording the command, or working out the answer
export type ServerAssistantState = 'listening' | 'recording' | 'thinking';

export interface ServerAssistantEvent {
    time: Date;
    // "error": e.g. no command after the wake word
    type: 'wake_word_detected' | 'error';
    text: string;
}

export interface TimedAnswer {
    time: Date;
    answer: AssistantAnswer;
}

export interface ServerAssistantOptions {
    // This microphone's own wake word sensitivity, undefined uses the saved one
    sensitivity?: number;
    // false: the page listens for the wake word itself and calls listenNow when it hears it
    detectWakeWord?: boolean;
}

// The audio worklet hands over 128 samples at a time, sending each one would be hundreds of messages a second
const SEND_EVERY_MS = 100;
const HISTORY_LENGTH = 20;

const AUDIO_MIME_TYPES: Record<string, string> = { mp3: 'audio/mpeg', wav: 'audio/wav', opus: 'audio/ogg' };

// Voice commands through the backend (backend/py/api/assistant_voice.py): streams this browser's microphone
// the same way a smart home microphone does, shows what the backend does and plays its spoken replies
export function useServerAssistant() {

    const status = ref<ServerConnectionStatus>('stopped');
    const state = ref<ServerAssistantState>('listening');
    const errorMessage = ref('');

    const events = ref<ServerAssistantEvent[]>([]);
    const answers = ref<TimedAnswer[]>([]);

    // How loud the microphone is, 0-1, to see that it hears something
    const microphoneLevel = ref(0);

    let socket: WebSocket | undefined;
    let microphone: MediaStream | undefined;
    let audioContext: AudioContext | undefined;
    let replyAudio: HTMLAudioElement | undefined;
    let replyAudioFormat = 'mp3';
    let unsentSamples: Float32Array[] = [];
    let unsentLength = 0;

    function addToHistory<T>(history: T[], item: T) {

        history.unshift(item);
        history.length = Math.min(history.length, HISTORY_LENGTH);
    }

    function showError(message: string) {

        stop();
        status.value = 'error';
        errorMessage.value = message;
    }

    async function start(options: ServerAssistantOptions = {}) {

        stop();
        status.value = 'connecting';
        errorMessage.value = '';

        // Browsers only give the microphone to https pages and localhost
        if (!navigator.mediaDevices) {

            showError('The microphone only works over https or on localhost.');
            return;
        }

        try {
            microphone = await navigator.mediaDevices.getUserMedia({ audio: true });
            audioContext = new AudioContext();
        }
        catch (error) {

            showError(`Couldn't use the microphone (${error instanceof Error ? error.message : String(error)})`);
            return;
        }

        const sampleRate = audioContext.sampleRate;

        socket = new WebSocket(getVoiceSocketUrl({ sampleRate, ...options }));
        socket.binaryType = 'arraybuffer';
        socket.onmessage = event => onMessage(event.data);

        socket.onclose = event => {

            // 1008: the backend refused the settings, e.g. a sample rate it doesn't take
            showError(`The connection to the backend closed (code ${event.code}${event.reason ? `: ${event.reason}` : ''})`);
        };

        socket.onopen = async () => {

            if (!audioContext || !microphone)
                return;

            const workletUrl = URL.createObjectURL(new Blob([MICROPHONE_PROCESSOR], { type: 'application/javascript' }));
            await audioContext.audioWorklet.addModule(workletUrl);
            URL.revokeObjectURL(workletUrl);

            const processor = new AudioWorkletNode(audioContext, 'microphone-processor');
            processor.port.onmessage = event => collectSamples(event.data, sampleRate * SEND_EVERY_MS / 1000);

            audioContext.createMediaStreamSource(microphone).connect(processor);

            // Without a click on the page first, the browser keeps the audio paused
            audioContext.onstatechange = () => {

                if (audioContext?.state == 'running')
                    status.value = 'connected';
            };

            audioContext.resume();
            status.value = audioContext.state == 'running' ? 'connected' : 'waiting-for-click';

            if (status.value == 'waiting-for-click')
                window.addEventListener('pointerdown', () => audioContext?.resume(), { once: true });
        };
    }

    function onMessage(data: string | ArrayBuffer) {

        // The spoken reply, after the answer it belongs to
        if (data instanceof ArrayBuffer) {

            playReply(new Blob([data], { type: AUDIO_MIME_TYPES[replyAudioFormat] ?? '' }));
            return;
        }

        const message = JSON.parse(data);

        switch (message.type) {

            case 'state':
                state.value = message.state;
                break;

            case 'wake_word_detected':
                addToHistory(events.value, { time: new Date(), type: 'wake_word_detected', text: message.wake_word });
                break;

            case 'error':
                addToHistory(events.value, { time: new Date(), type: 'error', text: message.message });
                break;

            case 'answer': {

                const { heard, actions, reply, person, voice, audio_format } = message;
                replyAudioFormat = audio_format ?? replyAudioFormat;
                addToHistory(answers.value, { time: new Date(), answer: { heard, actions, reply, person, voice } });
                break;
            }
        }
    }

    // A new reply cuts off the one still playing
    function playReply(audio: Blob) {

        replyAudio?.pause();

        const url = URL.createObjectURL(audio);
        replyAudio = new Audio(url);
        replyAudio.onended = () => URL.revokeObjectURL(url);
        replyAudio.play().catch(() => URL.revokeObjectURL(url));
    }

    // Records a command now, without the wake word
    function listenNow() {

        if (socket?.readyState == WebSocket.OPEN)
            socket.send(JSON.stringify({ type: 'listen' }));
    }

    function collectSamples(samples: Float32Array, samplesPerMessage: number) {

        microphoneLevel.value = Math.min(1, Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length) * 5);

        unsentSamples.push(samples);
        unsentLength += samples.length;

        if (unsentLength >= samplesPerMessage)
            sendSamples();
    }

    // As 16-bit PCM, what the backend expects
    function sendSamples() {

        const pcm = new Int16Array(unsentLength);
        let offset = 0;

        for (const chunk of unsentSamples) {

            for (const sample of chunk)
                pcm[offset++] = Math.max(-1, Math.min(1, sample)) * 0x7fff;
        }

        unsentSamples = [];
        unsentLength = 0;

        if (socket?.readyState == WebSocket.OPEN)
            socket.send(pcm.buffer);
    }

    function stop() {

        status.value = 'stopped';
        state.value = 'listening';

        if (socket) {

            // Closed on purpose, so its handlers mustn't report it (or overwrite the error that caused it)
            socket.onopen = socket.onmessage = socket.onclose = null;
            socket.close();
            socket = undefined;
        }

        microphone?.getTracks().forEach(track => track.stop());
        microphone = undefined;

        audioContext?.close();
        audioContext = undefined;

        unsentSamples = [];
        unsentLength = 0;
        microphoneLevel.value = 0;
    }

    onUnmounted(() => {

        stop();
        replyAudio?.pause();
    });

    return {
        status,
        state,
        errorMessage,
        events,
        answers,
        microphoneLevel,
        start,
        stop,
        listenNow,
        playReply
    };
}
