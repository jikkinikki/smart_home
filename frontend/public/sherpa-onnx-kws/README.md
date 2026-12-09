# sherpa-onnx keyword spotting (browser build)

Used by `src/composables/useWakeWord.ts` to listen for the wake word.

Built from sherpa-onnx v2.0.3 with `build-wasm-simd-kws.sh` (emsdk 4.0.23), with the English model
`sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01` in `wasm/kws/assets/`:

- `encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx`
- `decoder-epoch-12-avg-2-chunk-16-left-64.onnx` (the docs say the decoder doesn't gain from int8)
- `joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx`
- `tokens.txt`

The model is packed into `sherpa-onnx-wasm-kws-main.data`.

`bpe.vocab` is made from the model's `bpe.model` with sherpa-onnx's `scripts/export_bpe_vocab.py`.
The page uses it to turn a typed phrase into the model's tokens (what `sherpa-onnx-cli text2token` does in Python).

Building on Windows: CMake 3.29 loops forever ("build.ninja still dirty"), a newer CMake (4.x, with
`-DCMAKE_POLICY_VERSION_MINIMUM=3.5`) and Ninja work.
