import { onMounted, onUnmounted, ref, watch, type Ref } from 'vue';
import { loadKeywordVocabulary, toCleanPhrase, toKeywordTokens, type KeywordVocabulary } from '@/utils/keywordTokens';

export type WakeWordStatus =
    | 'loading'
    | 'waiting-for-permission'
    | 'permission-denied'
    | 'waiting-for-click'
    | 'listening'
    | 'error';

export interface HeardWakeWord {
    phrase: string;
    time: Date;
}

export interface WakeWordSettings {
    // undefined until the settings have loaded, nothing is listened for until then
    wakeWord: Ref<string | undefined>;
    // 1-100 %, see toDetectionSettings
    sensitivity: Ref<number>;
}

// sherpa-onnx's keyword spotting, built for the browser with the English model packed in (see its README.md)
const SHERPA_ONNX_URL = '/sherpa-onnx-kws';
const KEYWORD_VOCABULARY_URL = `${SHERPA_ONNX_URL}/bpe.vocab`;

// The sensitivity that gives the model's own default settings (threshold 0.25, boost 1)
const MODEL_DEFAULT_SENSITIVITY = 25;
// The boost at 1 %. sherpa-onnx's docs: the larger the boost, the easier the wake word triggers
const EASIEST_BOOST = 8;
// Changing the sensitivity rebuilds the keyword spotter, so wait until the slider stops moving
const SENSITIVITY_CHANGE_DELAY_MS = 300;

const DETECTED_LIGHT_MS = 2000;
const HEARD_HISTORY_LENGTH = 10;

// Sends the microphone's samples to the page in chunks (also used by useServerAssistant)
export const MICROPHONE_PROCESSOR = `
class MicrophoneProcessor extends AudioWorkletProcessor {
    process(inputs) {
        const samples = inputs[0][0];
        if (samples) this.port.postMessage(samples.slice());
        return true;
    }
}
registerProcessor('microphone-processor', MicrophoneProcessor);
`;

// The WebAssembly build can only be started once per page load, so every use shares it
let sherpaOnnxLoading: Promise<SherpaOnnxModule> | undefined;
let vocabularyLoading: Promise<KeywordVocabulary> | undefined;

function loadSherpaOnnx() {

    sherpaOnnxLoading ??= new Promise<SherpaOnnxModule>((resolve, reject) => {

        const module: SherpaOnnxModule = {
            onRuntimeInitialized: () => resolve(module),
            // Without this the model data is looked for next to the page instead of next to the script
            locateFile: fileName => `${SHERPA_ONNX_URL}/${fileName}`
        };
        window.Module = module;

        loadScript(`${SHERPA_ONNX_URL}/sherpa-onnx-kws.js`)
            .then(() => loadScript(`${SHERPA_ONNX_URL}/sherpa-onnx-wasm-kws-main.js`))
            .catch(reject);
    });

    return sherpaOnnxLoading;
}

function loadScript(url: string) {

    return new Promise<void>((resolve, reject) => {

        const script = document.createElement('script');
        script.src = url;
        script.onload = () => resolve();
        script.onerror = () => reject(new Error(`Couldn't load ${url}`));
        document.head.appendChild(script);
    });
}

// The sensitivity moves two of the model's settings together:
// - threshold: how sure the model must be before it reports the wake word, 0.01-0.99
//   (never 0: sherpa-onnx's wrapper replaces 0 with its default)
// - boost: how much the wake word is favored over other speech. 8 at 1 %, 1 at 25 %, 0.125 at 100 %,
//   which reaches further than the threshold alone at both ends.
function toDetectionSettings(sensitivityPercent: number) {

    const boost = sensitivityPercent < MODEL_DEFAULT_SENSITIVITY
        ? EASIEST_BOOST ** ((MODEL_DEFAULT_SENSITIVITY - sensitivityPercent) / (MODEL_DEFAULT_SENSITIVITY - 1))
        : 2 ** ((MODEL_DEFAULT_SENSITIVITY - sensitivityPercent) / 25);

    return {
        threshold: Math.min(0.99, Math.max(0.01, sensitivityPercent / 100)),
        boost
    };
}

// Listens on the microphone for the wake word in the settings, and follows changes to them.
// Any phrase works, the model doesn't need retraining: the phrase is turned into the model's tokens
// and the model listens for those.
export function useWakeWord({ wakeWord, sensitivity }: WakeWordSettings) {

    const status = ref<WakeWordStatus>('loading');
    const errorMessage = ref('');

    // What the model listens for, e.g. "▁HE Y ▁JA R VI S"
    const wakeWordTokens = ref('');
    // Why the model can't listen for the wake word in the settings, the microphone keeps running
    const wakeWordError = ref('');

    // True for a moment after the wake word was heard
    const isWakeWordHeard = ref(false);
    const heardHistory = ref<HeardWakeWord[]>([]);

    // How loud the microphone is, 0-1, to see that it hears something
    const microphoneLevel = ref(0);

    // Not reactive: Vue would wrap the WebAssembly objects in proxies
    let sherpaOnnx: SherpaOnnxModule | undefined;
    let vocabulary: KeywordVocabulary | undefined;
    let keywordSpotter: KeywordSpotter | undefined;
    let keywordStream: KeywordSpotterStream | undefined;

    let audioContext: AudioContext | undefined;
    let microphone: MediaStream | undefined;
    let microphonePermission: PermissionStatus | undefined;
    let detectedLightTimer: ReturnType<typeof setTimeout> | undefined;
    let sensitivityChangeTimer: ReturnType<typeof setTimeout> | undefined;
    let isUnmounted = false;

    // Why the model can't listen for this phrase, or undefined if it can
    async function findWakeWordProblem(phrase: string): Promise<string | undefined> {

        vocabularyLoading ??= loadKeywordVocabulary(KEYWORD_VOCABULARY_URL);
        const tokens = toKeywordTokens(toCleanPhrase(phrase), await vocabularyLoading);

        return tokens ? undefined : 'Use only letters and spaces';
    }

    watch(wakeWord, () => startKeywordSpotter());

    watch(sensitivity, () => {

        clearTimeout(sensitivityChangeTimer);
        sensitivityChangeTimer = setTimeout(startKeywordSpotter, SENSITIVITY_CHANGE_DELAY_MS);
    });

    // Replaces the keyword spotter with one for the current wake word and sensitivity
    function startKeywordSpotter() {

        // The model or the settings haven't loaded yet, this runs again once they have
        if (!sherpaOnnx || !vocabulary || wakeWord.value === undefined)
            return;

        const phrase = toCleanPhrase(wakeWord.value);
        const tokens = toKeywordTokens(phrase, vocabulary);

        if (!tokens) {

            wakeWordError.value = `The model can't listen for "${phrase}", pick another wake word in the assistant settings`;
            return;
        }

        const keywords = `${tokens.join(' ')} @${phrase.replaceAll(' ', '_')}`;
        const detectionSettings = toDetectionSettings(sensitivity.value);
        let spotter: KeywordSpotter;

        try {
            spotter = window.createKws!(sherpaOnnx, {
                featConfig: { samplingRate: 16000, featureDim: 80 },
                modelConfig: {
                    transducer: {
                        encoder: './encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx',
                        decoder: './decoder-epoch-12-avg-2-chunk-16-left-64.onnx',
                        joiner: './joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx'
                    },
                    tokens: './tokens.txt',
                    provider: 'cpu',
                    numThreads: 1,
                    debug: 0
                },
                maxActivePaths: 4,
                numTrailingBlanks: 1,
                keywordsScore: detectionSettings.boost,
                keywordsThreshold: detectionSettings.threshold,
                keywords: '',
                keywordsBuf: keywords,
                keywordsBufSize: new TextEncoder().encode(keywords).length
            });
        }
        catch {
            // The C++ code throws only a number, so there's no message to show
            wakeWordError.value = `The model can't listen for "${phrase}"`;
            return;
        }

        if (!spotter.handle) {

            wakeWordError.value = `The model can't listen for "${phrase}"`;
            return;
        }

        freeKeywordSpotter();

        keywordSpotter = spotter;
        keywordStream = spotter.createStream();
        wakeWordTokens.value = tokens.join(' ');
        wakeWordError.value = '';
    }

    function freeKeywordSpotter() {

        keywordStream?.free();
        keywordSpotter?.free();
        keywordStream = undefined;
        keywordSpotter = undefined;
    }

    function listenTo(samples: Float32Array, sampleRate: number) {

        microphoneLevel.value = Math.min(1, Math.sqrt(samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length) * 5);

        if (!keywordSpotter || !keywordStream)
            return;

        // The model resamples to its own 16 kHz
        keywordStream.acceptWaveform(sampleRate, samples);

        while (keywordSpotter.isReady(keywordStream)) {

            keywordSpotter.decode(keywordStream);

            if (keywordSpotter.getResult(keywordStream).keyword) {

                onWakeWordHeard();
                // Start over, otherwise the same words would be reported again
                keywordSpotter.reset(keywordStream);
            }
        }
    }

    function onWakeWordHeard() {

        isWakeWordHeard.value = true;

        heardHistory.value.unshift({ phrase: wakeWord.value ?? '', time: new Date() });
        heardHistory.value.length = Math.min(heardHistory.value.length, HEARD_HISTORY_LENGTH);

        clearTimeout(detectedLightTimer);
        detectedLightTimer = setTimeout(() => isWakeWordHeard.value = false, DETECTED_LIGHT_MS);
    }

    function showError(error: unknown) {

        status.value = 'error';
        errorMessage.value = error instanceof Error ? error.message : String(error);
    }

    async function startListening() {

        // Browsers only give the microphone to https pages and localhost
        if (!navigator.mediaDevices) {

            showError('The microphone only works over https or on localhost.');
            return;
        }

        status.value = 'waiting-for-permission';

        try {
            microphone = await navigator.mediaDevices.getUserMedia({ audio: true });
        }
        catch (error) {

            if (error instanceof DOMException && error.name == 'NotAllowedError')
                status.value = 'permission-denied';
            else
                showError(error);

            return;
        }

        if (isUnmounted) {

            stopListening();
            return;
        }

        try {
            audioContext = new AudioContext();

            const workletUrl = URL.createObjectURL(new Blob([MICROPHONE_PROCESSOR], { type: 'application/javascript' }));
            await audioContext.audioWorklet.addModule(workletUrl);
            URL.revokeObjectURL(workletUrl);

            const processor = new AudioWorkletNode(audioContext, 'microphone-processor');
            const sampleRate = audioContext.sampleRate;
            processor.port.onmessage = event => listenTo(event.data, sampleRate);

            audioContext.createMediaStreamSource(microphone).connect(processor);
        }
        catch (error) {

            showError(error);
            return;
        }

        // Without a click on the page first, the browser keeps the audio paused
        if (audioContext.state == 'suspended') {

            status.value = 'waiting-for-click';
            window.addEventListener('pointerdown', resumeAudio, { once: true });
            return;
        }

        status.value = 'listening';
    }

    async function resumeAudio() {

        // The page was left before the click, so the audio is already closed
        if (isUnmounted || !audioContext)
            return;

        await audioContext.resume();
        status.value = 'listening';
    }

    function stopListening() {

        microphone?.getTracks().forEach(track => track.stop());
        microphone = undefined;

        audioContext?.close();
        audioContext = undefined;

        microphoneLevel.value = 0;
    }

    // Follows the permission being changed in the browser's site settings while the page is open
    async function watchMicrophonePermission() {

        try {
            microphonePermission = await navigator.permissions.query({ name: 'microphone' as PermissionName });
        }
        catch {
            // The browser can't report the microphone permission, the start attempt shows it instead
            return;
        }

        microphonePermission.onchange = () => {

            const state = microphonePermission?.state;

            if (state == 'granted' && status.value == 'permission-denied')
                startListening();

            if (state == 'denied') {

                stopListening();
                status.value = 'permission-denied';
            }
        };
    }

    onMounted(async () => {

        vocabularyLoading ??= loadKeywordVocabulary(KEYWORD_VOCABULARY_URL);

        try {
            [sherpaOnnx, vocabulary] = await Promise.all([loadSherpaOnnx(), vocabularyLoading]);
        }
        catch (error) {

            showError(error);
            return;
        }

        if (isUnmounted)
            return;

        startKeywordSpotter();

        await watchMicrophonePermission();
        await startListening();
    });

    onUnmounted(() => {

        isUnmounted = true;

        clearTimeout(detectedLightTimer);
        clearTimeout(sensitivityChangeTimer);

        if (microphonePermission)
            microphonePermission.onchange = null;

        stopListening();
        freeKeywordSpotter();
    });

    return {
        status,
        errorMessage,
        wakeWordTokens,
        wakeWordError,
        isWakeWordHeard,
        heardHistory,
        microphoneLevel,
        findWakeWordProblem,
        startListening
    };
}
