# Model facts verified from the model card and Transformers docs

Checked 2026-11-22 against:

- <https://huggingface.co/google/embeddinggemma-2> (model card)
- <https://huggingface.co/docs/transformers/main/en/model_doc/embedding_gemma2> (Transformers docs)

Nothing below is taken from the issue text alone. Where the issue text and the
card disagree, the card is recorded here.

## Identity, licence and size

| Field | Verified value |
|---|---|
| Model id | `google/embeddinggemma-2` |
| Snapshot revision | `f9972ac22e696a105c482202646979e33e4b5a1e` |
| Licence | **Apache 2.0** (card header links `ai.google.dev/gemma/docs/gemma_4_license`; HF tag `license:apache-2.0`) |
| Gated | No (`gated=false`, `private=false` from the HF API) |
| Weights | `model.safetensors`, 1,488,915,288 bytes (~1.49 GB) |
| Parameters measured locally | 744.37 M in `SentenceTransformer("google/embeddinggemma-2")` at bf16 |
| Card parameter split | 130 M backbone + 140 M embedder + 170 M vision + 300 M audio = 740 M total |
| Output dimension | 768 (MRL truncation 512 / 256 / 128; re-normalise after slicing) |
| Text context | 8,192 tokens; sliding window 1,024 tokens |

The **270 M figure is not a second checkpoint**. It is the same checkpoint with
`config_kwargs={"vision_config": None, "audio_config": None}` (text only).
The card's effective sizes are: text only 270 M, text+image 440 M, text+audio
570 M, full multimodal 740 M.

## Accepted inputs

The model maps text (including code), images, video and audio, alone or
interleaved, into one 768-d space. Interleaving uses `<|image|>`, `<|video|>`
and `<|audio|>` placeholders in one 8,192-token sequence.

| Modality | Verified handling |
|---|---|
| Text | 1 token per subword, up to 8,192 tokens |
| Image | 280 tokens per image by default, so about 29 images; `max_soft_tokens` ∈ {70, 140, 280, 560, 1120} allows about 114 images |
| Video | 140 tokens per frame by default, about 58 frames ceiling. `EmbeddingGemma2VideoProcessor` defaults: `fps=1`, `max_frames=32`, `overflow_strategy="uniform"`, `add_timestamps=False`. FPS is configurable. |
| Audio | 25 tokens per second, about 327 s ceiling; **mono at 16 kHz** |
| Mixed | All modalities draw from the same 8,192-token budget, so mixing reduces each modality's maximum |

The processor is `EmbeddingGemma2Processor`, bundling tokenizer, image
processor, `Gemma4AudioFeatureExtractor` and `EmbeddingGemma2VideoProcessor`.
Sentence Transformers accepts per-sample dicts keyed `text`, `image`, `audio`,
`video`.

## Precision and runtime

- Run in **bfloat16 or float32**. The card explicitly says **do not use
  float16**: the activation range can produce NaN or silently degraded
  embeddings. This spike uses bf16 on the RTX 4070 Ti.
- Recommended entry point is Sentence Transformers `>=6.1.0`; the Transformers
  doc was written for the 5.24 main line. This spike used transformers 5.24.0
  and sentence-transformers 6.3.0.
- Mean-pool non-padded tokens, then L2-normalise in float32. Sentence
  Transformers does this; `normalize_embeddings=True` was used here.
- Optional task prompts (`Classification`, `Document`, `Clustering`, …) exist;
  the card says to evaluate with and without them. Text anchors and module text
  used `prompt_name="Classification"`.

## What this means for the issue's premise

The issue's "740M, natively multimodal text/code/image/video/audio into one
768-d space; 270M text-only variant" is accurate, with the correction that
270M is a configuration of the 740M checkpoint, not a separate model. The
Apache 2.0 claim is also correct, with the Gemma Prohibited Use Policy still
referenced by the card.
