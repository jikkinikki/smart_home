// The sherpa-onnx keyword spotting build in public/sherpa-onnx-kws/ is loaded with <script> tags,
// not imported, so it puts these on window.

interface SherpaOnnxModule {
    onRuntimeInitialized?: () => void;
    // Where to download the build's other files (.wasm, .data) from
    locateFile?: (fileName: string) => string;
}

interface KeywordSpotterConfig {
    featConfig: { samplingRate: number; featureDim: number };
    modelConfig: {
        transducer: { encoder: string; decoder: string; joiner: string };
        tokens: string;
        provider: string;
        numThreads: number;
        debug: number;
    };
    maxActivePaths: number;
    numTrailingBlanks: number;
    // Raises how likely the keyword is picked over other speech
    keywordsScore: number;
    // How sure the model must be before it reports a keyword, 0-1
    keywordsThreshold: number;
    // A file with the keywords. Leave empty when they're given in keywordsBuf.
    keywords: string;
    // The keywords, one per line: the keyword's tokens, then @ and the name reported when it's heard
    keywordsBuf: string;
    // keywordsBuf's length in UTF-8 bytes
    keywordsBufSize: number;
}

interface KeywordSpotterStream {
    acceptWaveform(sampleRate: number, samples: Float32Array): void;
    free(): void;
}

interface KeywordSpotterResult {
    // The name after @ in the keywords, empty while no keyword is heard
    keyword: string;
    tokens: string[];
    start_time: number;
}

interface KeywordSpotter {
    // 0 when the spotter couldn't be made, e.g. a keyword token isn't in the model's tokens
    handle: number;
    createStream(): KeywordSpotterStream;
    isReady(stream: KeywordSpotterStream): boolean;
    decode(stream: KeywordSpotterStream): void;
    reset(stream: KeywordSpotterStream): void;
    getResult(stream: KeywordSpotterStream): KeywordSpotterResult;
    free(): void;
}

interface Window {
    Module?: SherpaOnnxModule;
    createKws?: (module: SherpaOnnxModule, config: KeywordSpotterConfig) => KeywordSpotter;
}
