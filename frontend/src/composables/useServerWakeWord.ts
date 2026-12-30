import { onUnmounted, ref } from 'vue';
import { getWakeWordSocketUrl } from '@/api/AssistantApi';
import { MICROPHONE_PROCESSOR } from './useWakeWord';

export type ServerWakeWordStatus = 'stopped' | 'connecting' | 'listening' | 'error';

export interface ServerWakeWordEvent {
    time: Date;
    // "heard": the wake word was heard, "error": the backend can't listen for the wake word
    type: 'heard' | 'error';
    text: string;
}

// The audio worklet hands over 128 samples at a time, sending each one would be hundreds of messages a second
const SEND_EVERY_MS = 100;
const EVENT_HISTORY_LENGTH = 20;

// Streams this browser's microphone to the backend's wake word listener (backend/py/api/wake_word.py),
// the same way a smart home microphone does, and shows what the backend answers
export function useServerWakeWord() {

    const status = ref<ServerWakeWordStatus>('stopped');
    const errorMessage = ref('');
    const events = ref<ServerWakeWordEvent[]>([]);

    // How loud the microphone is, 0-1, to see that it hears something
    const microphoneLevel = ref(0);

    let socket: WebSocket | undefined;
    let microphone: MediaStream | undefined;
    let audioContext: AudioContext | undefined;
    let unsentSamples: Float32Array[] = [];
    let unsentLength = 0;

    function addEvent(type: ServerWakeWordEvent['type'], text: string) {

        events.value.unshift({ time: new Date(), type, text });
        events.value.length = Math.min(events.value.length, EVENT_HISTORY_LENGTH);
    }

    function showError(message: string) {

        stop();
        status.value = 'error';
        errorMessage.value = message;
    }

    // sensitivity: this microphone's own, undefined uses the saved one
    async function start(sensitivity?: number) {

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
        const samplesPerMessage = sampleRate * SEND_EVERY_MS / 1000;

        socket = new WebSocket(getWakeWordSocketUrl(sampleRate, sensitivity));
        socket.binaryType = 'arraybuffer';

        socket.onmessage = event => {

            const message = JSON.parse(event.data);

            if (message.heard)
                addEvent('heard', message.heard);

            if (message.error)
                addEvent('error', message.error);
        };

        socket.onclose = event => {

            // 1008: the backend refused the settings, e.g. a sample rate it doesn't take
            if (status.value != 'stopped')
                showError(`The connection to the backend closed (code ${event.code}${event.reason ? `: ${event.reason}` : ''})`);
        };

        socket.onopen = async () => {

            if (!audioContext || !microphone)
                return;

            const workletUrl = URL.createObjectURL(new Blob([MICROPHONE_PROCESSOR], { type: 'application/javascript' }));
            await audioContext.audioWorklet.addModule(workletUrl);
            URL.revokeObjectURL(workletUrl);

            const processor = new AudioWorkletNode(audioContext, 'microphone-processor');
            processor.port.onmessage = event => collectSamples(event.data, samplesPerMessage);

            audioContext.createMediaStreamSource(microphone).connect(processor);

            // The page was opened by a click (the start button), so the audio isn't held back
            await audioContext.resume();
            status.value = 'listening';
        };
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

    onUnmounted(stop);

    return {
        status,
        errorMessage,
        events,
        microphoneLevel,
        start,
        stop
    };
}
