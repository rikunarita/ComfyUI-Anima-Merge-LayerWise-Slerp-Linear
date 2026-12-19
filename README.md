# ComfyUI Anima Merge Layer-wise (Slerp / Linear)

<p align="center">
  <img alt="ComfyUI Anima Merge Layer-wise (Slerp / Linear)" src="assets/anima-merge-thumbnail.svg" width="860">
</p>

<p align="center">
  <b>English</b> | <a href="README.ja.md">日本語</a> | <a href="README.zh-CN.md">简体中文</a> | <a href="README.zh-TW.md">繁體中文</a>
</p>

<p align="center">
  <a href="https://github.com/rikunarita/ComfyUI-Anima-Merge-LayerWise-Slerp-Linear/actions/workflows/test.yml"><img alt="Tests" src="https://github.com/rikunarita/ComfyUI-Anima-Merge-LayerWise-Slerp-Linear/actions/workflows/test.yml/badge.svg"></a>
  <a href="https://github.com/rikunarita/ComfyUI-Anima-Merge-LayerWise-Slerp-Linear/actions/workflows/build.yml"><img alt="Build binaries" src="https://github.com/rikunarita/ComfyUI-Anima-Merge-LayerWise-Slerp-Linear/actions/workflows/build.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <br>
  <a href="https://www.python.org/"><img alt="Python 3.12–3.15" src="https://img.shields.io/badge/Python-3.12--3.15-3776AB?logo=python&logoColor=white"></a>
  <a href="https://www.rust-lang.org/"><img alt="Rust 2024" src="https://img.shields.io/badge/Rust-edition_2024-000000?logo=rust&logoColor=white"></a>
  <img alt="JavaScript ES2026" src="https://img.shields.io/badge/JavaScript-ES2026-F7DF1E?logo=javascript&logoColor=black">
  <br>
  <a href="https://github.com/Comfy-Org/ComfyUI"><img alt="ComfyUI 0.49.1 tested" src="https://img.shields.io/badge/ComfyUI_tested-0.49.1-1f1f1f"></a>
  <a href="https://pytorch.org/"><img alt="PyTorch" src="https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white"></a>
  <a href="https://github.com/huggingface/safetensors"><img alt="safetensors" src="https://img.shields.io/badge/safetensors-FFD21E?logo=huggingface&logoColor=black"></a>
  <a href="https://pyo3.rs/"><img alt="PyO3 0.30" src="https://img.shields.io/badge/PyO3-0.30-CE412B"></a>
  <a href="https://github.com/rayon-rs/rayon"><img alt="Rayon 1.12" src="https://img.shields.io/badge/Rayon-1.12-8A2BE2"></a>
  <br>
  <img alt="Linux x86_64 and aarch64" src="https://img.shields.io/badge/Linux-x86__64_%7C_aarch64-FCC624?logo=linux&logoColor=black">
  <img alt="macOS Universal2" src="https://img.shields.io/badge/macOS-Universal_2_(Intel_%7C_Apple_Silicon)-000000?logo=apple&logoColor=white">
  <img alt="Windows x86_64 and ARM64" src="https://img.shields.io/badge/Windows-x86__64_%7C_ARM64-0078D4">
  <br>
  <img alt="Verified on Intel and AMD x86_64" src="https://img.shields.io/badge/verified-Intel_%7C_AMD_x86__64-2ea44f">
</p>

Merge Anima models layer by layer with Slerp or linear interpolation, with a slider for every block and for
the LLM adapter. Supports the architecture-expanded **Anima 2.9B** and **Anima 3.8B** as well as the original 2B,
and also works with Cosmos Predict 2 2B.

## Features

- **Slerp or linear**, with a separate slider for every block, the embedders, the final layer and the LLM adapter
- **2B, 2.9B and 3.8B**: one merge node per architecture, and models of different generations can be merged
  (see [Merging different generations](#merging-different-generations))
- **One loader, one input**: the loader node loads model 1 and model 2 and hands them to the merge node as a single value
- **Layer guide on screen**: put the pointer on a slider and a panel beside the node says what that layer does
- **Full precision**: weights are read from your model files, computed in float64 on the CPU, and rounded once to
  FP64, FP32, BF16 (default) or FP16
- **Light on memory**: merging only computes coefficients, and saving handles one tensor at a time
- **Merge history in the file**, which stays readable after merging merged models again and again
- **No build step and no extra Python packages**: binaries for Linux, macOS and Windows are included
- **English, Japanese, Simplified and Traditional Chinese**, following ComfyUI's language setting
- **Verified on Intel / AMD x86_64**, with automated tests on every build and in a real ComfyUI installation

## Install

With [comfy-cli](https://github.com/Comfy-Org/comfy-cli):

```bash
comfy node install comfyui-anima-merge-layerwise-slerp-linear
```

Or clone into `custom_nodes`:

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/rikunarita/ComfyUI-Anima-Merge-LayerWise-Slerp-Linear
```

Restart ComfyUI. The nodes are in the folder **Anima Merge Layer-wise (Slerp ∕ Linear)** of the node library. The
`∕` in that name is U+2215 (DIVISION SLASH), which looks like `/`: ComfyUI cuts category names at every real `/`, which
would split the name into two folders.

> **Upgrading from the old package `comfyui-anima-merge-slerp-linear`:** this package replaces it under a new name
> (`comfyui-anima-merge-layerwise-slerp-linear`), and its nodes are new: `ModelMergeAnima` and `ModelMergeAnimaSave` no
> longer exist. Workflows that use them must be rebuilt with the loader, a merge node and the save node. Files merged
> with the old package keep their history.

## Quick start

```text
Anima Merge Layer-wise Loader ── models ── Anima Merge Layer-wise 3.8B ── model ── Anima Merge Layer-wise Save
  model1: file or MODEL                      (or 2.9B, or 2B)
  model2: file or MODEL
```

1. In the loader, choose the two model files (or connect `MODEL` inputs), and connect `models` to the merge node for the
   **larger** of the two architectures: 2B for 28 blocks, 2.9B for 40, 3.8B for 52.
2. Every slider is **model1's share**: `1.0` keeps model1, `0.0` takes model2.
3. Sliders start at `1.0`, so **set them first**: with the defaults the result is model1.
4. Run. The file is written to `ComfyUI/output/diffusion_models/`.
5. To use it, move it to `ComfyUI/models/diffusion_models/`.

The merged `MODEL` can also go straight into a sampler to try a ratio before saving it.

## Nodes

### Anima Merge Layer-wise Loader

| Input                                     | Meaning                                                                              |
| ----------------------------------------- | ------------------------------------------------------------------------------------ |
| `model1`, `model2`                        | Files in `models/diffusion_models`                                                   |
| `model1_dtype`, `model2_dtype`            | `as_stored` (default) keeps the type stored in the file; `default` lets ComfyUI pick |
| `model1_input`, `model2_input` (optional) | A `MODEL` to use instead of the file: a merge result, a model with a LoRA            |

The output `models` carries both models as one value. Every merge node has exactly this one input terminal.
With `as_stored`, an FP32 file is loaded as FP32 and nothing is rounded before the merge. It needs twice the memory of a
BF16 file.

### Merge nodes

| Node                                         | ID                       | Models it merges                  | Sliders |
| -------------------------------------------- | ------------------------ | --------------------------------- | ------- |
| Anima Merge Layer-wise 2B (Slerp / Linear)   | `AnimaMergeLayerWise20B` | 2B (28 blocks)                    | 33      |
| Anima Merge Layer-wise 2.9B (Slerp / Linear) | `AnimaMergeLayerWise29B` | 2.9B (40 blocks), and 2B          | 45      |
| Anima Merge Layer-wise 3.8B (Slerp / Linear) | `AnimaMergeLayerWise38B` | 3.8B (52 blocks), and 2.9B and 2B | 58      |

| Input                                             | Meaning                                                       |
| ------------------------------------------------- | ------------------------------------------------------------- |
| `models`                                          | The output of the loader                                      |
| `merge_mode`                                      | `slerp` or `linear`                                           |
| `x_embedder.`, `t_embedder.`, `t_embedding_norm.` | Input and timestep embedders                                  |
| `blocks.0.` …                                     | The transformer blocks (up to `blocks.27.`, `.39.` or `.51.`) |
| `final_layer.`                                    | Output layer                                                  |
| `llm_adapter.`                                    | Anima's text adapter (no effect on Predict 2)                 |
| `anima_v2_connector.` (3.8B node only)            | The Semantic Connector of 3.8B v1.1 files                     |

While the pointer is on one of the layer sliders, and while you drag it, a panel beside the node describes the
layer. The descriptions are **a rough guide, not a guarantee**: those of `blocks.0.` to `blocks.27.` summarise
[crody's article on Anima merging](https://note.com/crody/n/n691b389d46d0) (in Japanese), which reports the
author's experience; the others follow from the structure of the model.

**Slerp** turns the direction of each weight tensor along the arc between the two models and interpolates
its length, so merged weights do not shrink the way an average of two different directions does.

Some tensors have no meaningful arc and are merged **linearly** even in `slerp` mode: biases and other
1-D tensors, tensors under 64 elements, nearly parallel or opposite tensors (|cos| > 0.9995), tensors that
are almost zero, tensors holding NaN or Inf, and the rare case where the Slerp result would not fit in
the data type of the merged model (that of the larger model, model1 if they are equally large) or in the saved type. The console shows how many tensors used each method.

### Merging different generations

The 2.9B and 3.8B models were made by inserting 12 new blocks between the blocks of the previous generation, so block
numbers shift from generation to generation. Each merge node therefore takes models of **its own generation and of every
earlier one**, and puts each block of a smaller model next to the block of the larger model that holds the same weights.

- The sliders are numbered like the node's own architecture (`blocks.0.` to `blocks.51.` on the 3.8B node).
- The result has the layout of the **larger** of the two models and starts from its weights. Blocks that both models have
  are merged; the others keep the larger model's weights.
- A slider is **ignored** for a block that only one of the models has, or that neither has. For example, `blocks.2.` of
  the 2.9B node when one model is 2B; or the 12 sliders of the new 3.8B blocks when two 2.9B models are merged in the
  3.8B node (the result is a 2.9B model).
- A model with more blocks than the node supports, such as a 3.8B model in the 2.9B node, is refused.

| Generation | Blocks inserted into the previous one (numbered in this generation) | Source                                                                                               |
| ---------- | ------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| 2.9B       | 2, 5, 8, 11, 14, 17, 21, 24, 27, 30, 33, 36                         | `expand_manifest.json` published with [Anima-2.9B](https://huggingface.co/Gazingstars123/Anima-2.9B) |
| 3.8B       | 3, 7, 11, 15, 19, 23, 27, 31, 35, 39, 43, 47                        | Not published. Found by comparing the released weights; two independent community analyses agree     |

The panel for the layer sliders shows the 2B description for every block a model inherited from 2B, and says which blocks
were added later.

### The 3.8B connector

Anima 3.8B v1.1 files bundle the weights of the Semantic Connector v2 (`net.anima_v2_connector.*`) next to the diffusion
model. ComfyUI ignores them; the 3.8B node handles them as extra tensors of the file:

- If both models have a connector, it is merged with the `anima_v2_connector.` slider. If only one has it, it is copied.
- The saved file gets the connector under its original names, with the file's `architecture` and `anima_v2_*` metadata,
  so loaders that read the connector can use it.
- The connector is tied to the `llm_adapter` of the model it comes from. If you merge `llm_adapter` as well, the node
  warns, because the connector's quality anchor no longer matches.
- The 2B and 2.9B nodes do not carry a connector.

### Anima Merge Layer-wise Save

| Input             | Default                        | Meaning                                                |
| ----------------- | ------------------------------ | ------------------------------------------------------ |
| `model`           |                                | The model to save (merged or not)                      |
| `filename_prefix` | `diffusion_models/anima_merge` | Relative to ComfyUI's output folder                    |
| `save_dtype`      | `BF16`                         | `FP64`, `FP32`, `BF16` or `FP16`                       |
| `record_metadata` | `ON`                           | Write the merge history and the workflow into the file |

| `save_dtype`   | Approximate size of an Anima model |
| -------------- | ---------------------------------- |
| `BF16`, `FP16` | 4 GB                               |
| `FP32`         | 8 GB                               |
| `FP64`         | 17 GB                              |

When loading a file, ComfyUI picks the inference type for your device, so FP64 or FP32 storage does not by
itself mean FP64 or FP32 sampling. `FP16` has a much smaller range than `BF16`; values beyond it are stored
as the largest FP16 value and reported.

> ComfyUI's own save node also accepts the merged model, but it stores the data type of the larger model and writes
> neither the merge history nor the warnings.

## Precision

ComfyUI may convert weights while loading a model, for example from FP32 to BF16 on a GPU that prefers it.
Merging the converted weights would lose precision, so this node reads the weights from your safetensors
files. A file tensor is used only if converting it to the loaded type gives exactly the loaded tensor.

- The save node recomputes every weight from those source weights in float64 and rounds it once, so a chain
  of merges loses nothing on the way. Patches added after merging, such as LoRAs, are included.
- If a weight cannot be matched to its file (another node changed it in memory, the file was replaced, or the
  model does not come from a safetensors file), the weight in memory is used. The console says so, and the
  saved file carries a warning.
- What **another** node mixes in, such as the second model of a core merge node, is taken as ComfyUI holds it
  in memory.
- The sampled preview uses the data type of the larger model (model1 if they are equally large). The saved file is the precise result.

## Merge history

With `record_metadata` on, the file's safetensors metadata says how it was made. Every model file and every
step has an id derived from its content, so when you merge merged models, their histories are combined and
shared ancestors appear once.

```text
Anima merge history, oldest first.
"model1 share" is the weight of model1: 1 keeps model1, 0 takes model2.

[f:1c9e4b0a7d21f3a8] model file "anima-base.safetensors"
    sha256 1c9e4b0a7d21f3a8…
[f:8b2d67c40e9a5511] model file "style.safetensors"
    sha256 8b2d67c40e9a5511…
[m:5a0f93e1b7c24d60] slerp merge of model1 [f:1c9e4b0a7d21f3a8] and model2 [f:8b2d67c40e9a5511]
    model1 share: x_embedder 1, t_embedder 1, t_embedding_norm 1, blocks 0-13 0.5, blocks 14-27 1, final_layer 1, llm_adapter 1
[s:77d1c0ab45e8f902] saved as BF16 from [m:5a0f93e1b7c24d60] on 2026-12-15
    file: "anima_merge_00001_.safetensors"

This file: [s:77d1c0ab45e8f902]
```

| Metadata key              | Content                                                                        |
| ------------------------- | ------------------------------------------------------------------------------ |
| `anima_merge.history`     | The text above                                                                 |
| `anima_merge.record`      | The same records as JSON                                                       |
| `anima_merge.data_sha256` | Hash of the weights, to notice if another tool rewrote them                    |
| `anima_merge.warnings`    | NaN or Inf, clamped values, or weights that could not be matched to their file |

Only file names are recorded, never folder paths. With the switch off, no history, workflow or prompt is
written; the warnings still are.

What the history cannot tell: LoRA names (only the number of tensors changed, and an id that differs for
different patches), the origin of a model whose loader does not record a file path, and anything a tool that
strips metadata has removed.

## NaN and Inf

Models containing NaN or Inf are **merged anyway**. The affected values stay NaN or Inf, the console says
which tensors they are, and the saved file carries a warning. A slider set to `0.0` or `1.0` copies that
side exactly, so NaN or Inf on the other side does not spread.

## Compatibility

- Anima with Anima, or Cosmos Predict 2 2B with Cosmos Predict 2 2B, in any mix of the 28, 40 and 52 block
  generations that the node accepts (see [Merging different generations](#merging-different-generations)).
- The model class, weight names and shapes must match exactly. Otherwise the node stops with an error that
  says what differs. This covers Anima with Predict 2, and the 14B models.
- FP32, FP16, BF16 and FP8 (including ComfyUI's quantized formats) can be mixed freely. Loaders that keep
  weights in their own formats, such as GGUF, are not tested.
- Diffusion model weights only; text encoders and VAE are not touched.
- Linux needs glibc 2.28 or newer, macOS 11 or newer. Python 3.12 to 3.15, including the free-threaded build
  of 3.15. All merging runs on the CPU.
- Node names, slider names, logs, errors and file metadata are in English.

### Tested platforms

| Platform                                | How it is verified                                                                                |
| --------------------------------------- | ------------------------------------------------------------------------------------------------- |
| **Intel / AMD x86_64** (Linux, Windows) | **Verified**: the full test suite with ComfyUI on every build, and in a real ComfyUI installation |
| Linux aarch64, Apple Silicon            | The full test suite with ComfyUI on every build                                                   |
| Intel Mac, Windows ARM64                | The Rust core only: there is no current PyTorch package for them on PyPI                          |

## Build from source

Needed only if you change the Rust code. You need [Rust](https://rustup.rs/) and Python 3.12 or newer.

```bash
rustup component add llvm-tools-preview                 # for profile-guided optimisation
python scripts/build_native.py                          # writes bin/<platform>/
python scripts/build_native.py --python-t python3.15t   # also the free-threaded binary
```

On Linux this also runs BOLT (`apt install bolt-23`, or pass `--no-bolt`).

```bash
python -m pytest tests                                 # core tests
COMFYUI_PATH=/path/to/ComfyUI python -m pytest tests   # plus the node tests
```

## Technical design

### Layout

| Path                | Role                                                              |
| ------------------- | ----------------------------------------------------------------- |
| `rust/core`         | Conversions, statistics, coefficients, evaluation (no Python)     |
| `rust/py`           | PyO3 bindings (`abi3` for 3.12+, `abi3t` for free-threaded 3.15+) |
| `nodes.py`          | The merge and save nodes, compatibility checks                    |
| `loader.py`         | The loader node and the value it hands to the merge nodes         |
| `architectures.py`  | The 2B, 2.9B and 3.8B block layouts and the maps between them     |
| `tensors.py`        | Weights as combinations of source tensors; the ComfyUI patch      |
| `originals.py`      | Reads and verifies the weights in the source files                |
| `history.py`        | Merge records                                                     |
| `writer.py`         | Streaming safetensors writer                                      |
| `native.py`         | Picks the binary in `bin/`                                        |
| `web/js`, `locales` | The layer guide and the translations                              |

Tensors are handed to Rust as buffers over their CPU memory, without copies, and the GIL is released while
Rust works.

### Weights are expressions

A merged weight is stored as `Σ coefficient × source`. Merging two expressions is again such a sum:
coefficients are multiplied through and equal sources are added up. A chain of any length is therefore
evaluated directly from the originals, with a single final rounding.

A source is the tensor of the model file (memory mapped), or the tensor in memory when the two hold the same
bytes or cannot be matched. Quantized weights are dequantized in float64. A weight that another node patched
(LoRA) is evaluated in float64 and the patches are applied to it in float64.

### Merge math

With `r` = model1's share:

- **Linear:** `out = r·a + (1−r)·b`
- **Slerp:** with `θ = acos(a·b / |a||b|)` and `q = |b| / |a|`:
  `c1 = sin(rθ)/sin θ · (r + (1−r)q)`, `c2 = sin((1−r)θ)/sin θ · (r/q + (1−r))`, `out = c1·a + c2·b`.
  The direction moves along the arc and the norm is `r|a| + (1−r)|b|`.

The sign of `b` is never flipped: `v` and `−v` are different weights. Norms are computed with power-of-two
scaling, so they neither overflow nor underflow.

### Numerics

- Every supported type widens to float64 without loss.
- Narrowing happens once, to nearest with ties to even. BF16 and FP16 go through float32 with round-to-odd,
  which avoids the double rounding of a plain float64 → float32 → 16-bit conversion.
- A finite value too large for the target becomes the largest finite value, never Inf.
- Ratios 0 and 1 are copies; there is no `0 × Inf`.
- Work is split into fixed chunks and sums are accumulated in a fixed order. No fused multiply-add is used,
  so the bits do not depend on the thread count or the instruction set. AVX2 and AVX-512 variants are chosen
  at run time on x86_64.

### ComfyUI integration

The merge node returns a clone of the larger of the two models (model1 if they are equally large) whose patches are lazy weight adapters. ComfyUI builds a merged
weight (in that model's type) only when it needs it, and the adapter keeps it so that low-VRAM patching does not
recompute it at every step. When another node computes with a merged weight in float64, it gets the float64
value. Core nodes such as `ModelMergeSimple` can consume the result.

The save node evaluates one tensor at a time straight into the target type and writes it out. The header is
written last, into space reserved for it, and the file appears under its final name only when complete.

The layer guide is a small front-end extension that works with both the classic canvas and Nodes 2.0. It
never takes pointer events.

### Record ids

`f:` is the start of the file's SHA-256. `m:` hashes the mode, both parent ids and all shares. `x:` hashes the
parent id and the patches. `s:` hashes the parent id and the data type. Identical steps therefore get
identical ids, which is what makes histories from different files combine cleanly.

`e:` marks a file whose weights another tool rewrote after it was saved, and `u:` a model that could not be
identified from a file (its id is random, so such models are never taken for one another).

### Release builds

[`build.yml`](.github/workflows/build.yml) runs on any branch when the native sources change:

| Platform               | Optimisation                                                     |
| ---------------------- | ---------------------------------------------------------------- |
| Linux x86_64 / aarch64 | fat LTO, PGO (in `manylinux_2_28`), BOLT                         |
| macOS                  | fat LTO, PGO on Apple Silicon and on Intel, combined with `lipo` |
| Windows x86_64 / ARM64 | fat LTO, PGO                                                     |

BOLT only supports the Linux binary format. The binaries are tested on their platforms and committed to
`bin/` with `SHA256SUMS`, `BUILD_INFO.json` and a build provenance attestation:

BOLT rewrites the program headers, so the build restores the `PT_GNU_STACK` header afterwards. Without it glibc 2.41 and newer refuse to load the library. The Linux jobs run on Ubuntu 26.04 and check this.

```bash
gh attestation verify bin/linux-x86_64/_anima_merge_core.abi3.so --repo rikunarita/ComfyUI-Anima-Merge-LayerWise-Slerp-Linear
```

On Intel Macs and Windows on Arm, only the core is tested: there is no current PyTorch package for them on
PyPI.

### Publishing

When `version` in `pyproject.toml` changes on `main`, [`publish.yml`](.github/workflows/publish.yml) publishes it to the Comfy Registry with [publish-node-action](https://github.com/Comfy-Org/publish-node-action). It can also be run by hand, and it stops if `bin/` is older than the sources. It needs the repository secret `REGISTRY_ACCESS_TOKEN`.

## License

[MIT](LICENSE)
