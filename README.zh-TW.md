# ComfyUI Anima Merge Layer-wise (Slerp / Linear)

<p align="center">
  <img alt="ComfyUI Anima Merge Layer-wise (Slerp / Linear)" src="assets/anima-merge-thumbnail.svg" width="860">
</p>

<p align="center">
  <a href="README.md">English</a> | <a href="README.ja.md">日本語</a> | <a href="README.zh-CN.md">简体中文</a> | <b>繁體中文</b>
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

依層用 Slerp 或線性插值合併 Anima 模型，每個層和 LLM 轉接器都有獨立滑桿。除原版 2B 外，還支援改造了架構的
**Anima 2.9B** 和 **Anima 3.8B**，也適用於 Cosmos Predict 2 2B。

## 特色

- **Slerp 或線性**可選；每個層、各嵌入器、最終層和 LLM 轉接器都有獨立滑桿
- **支援 2B、2.9B 和 3.8B**：每種架構有各自的合併節點，不同世代的模型也可以互相合併
  （見[合併不同世代的模型](#合併不同世代的模型)）
- **一個載入器、一個輸入**：載入器節點讀取模型 1 和模型 2，並作為一個值交給合併節點
- **介面內的層說明**：把游標移到滑桿上，節點旁邊會顯示該層的作用
- **高精度**：從模型檔案讀取權重，在 CPU 上以 float64 計算，只捨入一次到 FP64、FP32、BF16（預設）或 FP16
- **省記憶體**：合併時只計算係數，儲存時逐一處理張量
- **把合併歷史寫入檔案**，即使反覆合併已合併的模型仍可閱讀
- **不必編譯、不必額外的 Python 套件**：附上 Linux、macOS 和 Windows 的二進位檔
- 支援**英文、日文、簡體中文和繁體中文**，依照 ComfyUI 的語言設定
- **Intel / AMD x86_64 已驗證**：每次建置都會自動測試，並已在真實的 ComfyUI 中確認

## 安裝

使用 [comfy-cli](https://github.com/Comfy-Org/comfy-cli)：

```bash
comfy node install comfyui-anima-merge-layerwise-slerp-linear
```

或複製到 `custom_nodes`：

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/rikunarita/ComfyUI-Anima-Merge-LayerWise-Slerp-Linear
```

重新啟動 ComfyUI。節點位於節點庫的 **Anima Merge Layer-wise (Slerp ∕ Linear)** 資料夾。名稱中的 `∕` 是 U+2215
（DIVISION SLASH），外觀與 `/` 相似：ComfyUI 會在每個真正的 `/` 處切分分類名稱，名稱會被拆成兩個資料夾。

> **從舊套件 `comfyui-anima-merge-slerp-linear` 遷移：** 本套件以新名稱（`comfyui-anima-merge-layerwise-slerp-linear`）取代它，
> 節點也已更換：`ModelMergeAnima` 和 `ModelMergeAnimaSave` 已不存在。使用它們的工作流程需要用載入器、合併節點和儲存節點重新建立。
> 用舊套件合併的檔案，其歷史記錄仍可讀取。

## 快速上手

```text
Anima Merge Layer-wise Loader ── models ── Anima Merge Layer-wise 3.8B ── model ── Anima Merge Layer-wise Save
  model1：檔案或 MODEL                       （或 2.9B、2B）
  model2：檔案或 MODEL
```

1. 在載入器中選擇兩個模型檔案（或連接 `MODEL` 輸入），並把 `models` 接到兩者中**較大**架構的合併節點：
   28 層用 2B，40 層用 2.9B，52 層用 3.8B。
2. 所有滑桿都表示 **model1 的占比**：`1.0` 保留 model1，`0.0` 使用 model2。
3. 滑桿預設為 `1.0`，**請先設定數值**：維持預設時輸出就是 model1。
4. 執行。檔案會寫入 `ComfyUI/output/diffusion_models/`。
5. 使用前，請把它移到 `ComfyUI/models/diffusion_models/`。

合併得到的 `MODEL` 也可以直接接到取樣器，在儲存之前先試用比例。

## 節點

### Anima Merge Layer-wise Loader

| 輸入                                   | 含義                                                               |
| -------------------------------------- | ------------------------------------------------------------------ |
| `model1`, `model2`                     | `models/diffusion_models` 中的檔案                                 |
| `model1_dtype`, `model2_dtype`         | `as_stored`（預設）保持檔案中儲存的型別；`default` 由 ComfyUI 選擇 |
| `model1_input`, `model2_input`（可選） | 用來取代檔案的 `MODEL`：合併結果、套用了 LoRA 的模型等             |

輸出 `models` 把兩個模型合成一個值。合併節點只有這一個輸入端子。
使用 `as_stored` 時，FP32 檔案按 FP32 載入，合併之前不會有任何捨入。所需記憶體是 BF16 檔案的兩倍。

### 合併節點

| 節點                                         | ID                       | 可合併的模型               | 滑桿數 |
| -------------------------------------------- | ------------------------ | -------------------------- | ------ |
| Anima Merge Layer-wise 2B (Slerp / Linear)   | `AnimaMergeLayerWise20B` | 2B（28 層）                | 33     |
| Anima Merge Layer-wise 2.9B (Slerp / Linear) | `AnimaMergeLayerWise29B` | 2.9B（40 層）和 2B         | 45     |
| Anima Merge Layer-wise 3.8B (Slerp / Linear) | `AnimaMergeLayerWise38B` | 3.8B（52 層）以及 2.9B、2B | 58     |

| 輸入                                              | 含義                                                  |
| ------------------------------------------------- | ----------------------------------------------------- |
| `models`                                          | 載入器的輸出                                          |
| `merge_mode`                                      | `slerp` 或 `linear`                                   |
| `x_embedder.`, `t_embedder.`, `t_embedding_norm.` | 輸入與時間步嵌入器                                    |
| `blocks.0.` …                                     | Transformer 層（最多到 `blocks.27.`、`.39.`、`.51.`） |
| `final_layer.`                                    | 輸出層                                                |
| `llm_adapter.`                                    | Anima 的文字轉接器（對 Predict 2 無效）               |
| `anima_v2_connector.`（僅 3.8B 節點）             | 3.8B v1.1 檔案內建的 Semantic Connector               |

游標停在層滑桿上以及拖曳滑桿時，節點旁邊會顯示該層的說明。說明**僅供參考，並不保證效果**：`blocks.0.` 至
`blocks.27.` 的說明摘要自 [crody 關於 Anima 合併的文章](https://note.com/crody/n/n691b389d46d0)（日文，內容為作者的經驗），
其餘部分依模型結構撰寫。

**Slerp** 讓每個權重張量的方向沿著兩個模型之間的弧線轉動，長度則另外插值，因此合併後的權重不會像直接平均兩個
不同方向那樣變小。

有些張量談不上弧線，即使在 `slerp` 模式下也以**線性**合併：偏置等一維張量、元素少於 64 的張量、幾乎平行或相反的
張量（|cos| > 0.9995）、幾乎為零的張量、含 NaN 或 Inf 的張量，以及 Slerp 結果超出合併結果型別（較大模型的型別）或儲存型別範圍的
罕見情況。主控台會顯示每種方式處理了多少張量。

### 合併不同世代的模型

2.9B 和 3.8B 是在上一世代的層之間插入 12 個新層而成的，所以層號會隨世代而移動。因此每個合併節點接受**自己這一世代
以及所有更早世代**的模型，並把較小模型的每一層，對應到較大模型中權重相同的那一層。

- 滑桿的編號依該節點自己的架構（3.8B 節點是 `blocks.0.` 至 `blocks.51.`）。
- 結果採用兩個模型中**較大者**的層結構，並從它的權重出發。兩個模型都有的層會被合併，其餘的層保留較大模型的權重。
- 對只有一個模型有、或兩個模型都沒有的層，滑桿會被**忽略**。例如其中一個是 2B 時 2.9B 節點的 `blocks.2.`；或在
  3.8B 節點中合併兩個 2.9B 模型時，3.8B 新增的 12 層的滑桿（結果是 2.9B 模型）。
- 層數超出節點支援範圍的模型（例如把 3.8B 模型放進 2.9B 節點）會被拒絕。

| 世代 | 插入上一世代的層（依該世代的編號）           | 來源                                                                                         |
| ---- | -------------------------------------------- | -------------------------------------------------------------------------------------------- |
| 2.9B | 2, 5, 8, 11, 14, 17, 21, 24, 27, 30, 33, 36  | [Anima-2.9B](https://huggingface.co/Gazingstars123/Anima-2.9B) 附帶的 `expand_manifest.json` |
| 3.8B | 3, 7, 11, 15, 19, 23, 27, 31, 35, 39, 43, 47 | 未公布。透過比較已發布的權重得出，兩個獨立的社群分析結果一致                                 |

層說明面板對繼承自 2B 的每一層顯示 2B 的說明，並標明哪些層是後來新增的。

### 3.8B 的 Connector

Anima 3.8B v1.1 檔案除擴散模型外，還內建了 Semantic Connector v2 的權重（`net.anima_v2_connector.*`）。ComfyUI 會忽略它們，
3.8B 節點則把它們當作檔案的額外張量來處理：

- 兩個模型都有 Connector 時，用 `anima_v2_connector.` 滑桿合併；只有一個模型有時，原樣複製。
- 儲存的檔案會以原名寫入 Connector，並沿用檔案的 `architecture` 與 `anima_v2_*` 中繼資料，因此能讀取 Connector 的載入器可以直接使用。
- Connector 與來源模型的 `llm_adapter` 配套。如果同時合併 `llm_adapter`，Connector 的品質錨點就不再相符，節點會給出警告。
- 2B 和 2.9B 節點不處理 Connector。

### Anima Merge Layer-wise Save

| 輸入              | 預設值                         | 含義                             |
| ----------------- | ------------------------------ | -------------------------------- |
| `model`           |                                | 要儲存的模型（合併與否皆可）     |
| `filename_prefix` | `diffusion_models/anima_merge` | 相對於 ComfyUI 的輸出資料夾      |
| `save_dtype`      | `BF16`                         | `FP64`、`FP32`、`BF16` 或 `FP16` |
| `record_metadata` | `ON`                           | 將合併歷史和工作流程寫入檔案     |

| `save_dtype`   | Anima 模型的大約大小 |
| -------------- | -------------------- |
| `BF16`, `FP16` | 4 GB                 |
| `FP32`         | 8 GB                 |
| `FP64`         | 17 GB                |

載入檔案時，ComfyUI 會依裝置選擇推論型別，因此以 FP64 或 FP32 儲存並不代表以該精度取樣。`FP16` 的範圍遠小於
`BF16`，超出的值會存為 FP16 的最大值並給出提示。

> ComfyUI 內建的儲存節點也能儲存合併結果，但使用較大模型的資料型別，且不寫入合併歷史和警告。

## 精度

ComfyUI 載入模型時可能會轉換權重（例如在偏好 BF16 的 GPU 上把 FP32 轉成 BF16）。合併轉換後的權重會損失精度，
因此本節點從 safetensors 檔案讀取權重。只有當檔案中的張量轉換為載入型別後與已載入的張量完全一致時，才會使用它。

- 儲存節點從這些原始權重以 float64 重新計算並只捨入一次，因此連續多次合併不會在中途損失精度。合併之後加入的
  LoRA 等修補也會包含在內。
- 如果某個權重無法與檔案對應（被其他節點在記憶體中修改、檔案被替換，或模型並非來自 safetensors 檔案），則使用
  記憶體中的權重。主控台會提示，儲存的檔案中也會記錄警告。
- **其他**節點混入的部分（例如核心合併節點的第二個模型），使用 ComfyUI 記憶體中的值。
- 取樣預覽使用較大模型的資料型別。精確結果是儲存的檔案。

## 合併歷史

開啟 `record_metadata` 時，檔案的 safetensors 中繼資料會記錄它的製作過程。每個模型檔案和每個步驟都有由內容決定的
ID，因此合併已合併的模型時，它們的歷史會被整合，共同的祖先只出現一次。歷史文字為英文。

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

| 中繼資料鍵                | 內容                                                   |
| ------------------------- | ------------------------------------------------------ |
| `anima_merge.history`     | 上面的文字                                             |
| `anima_merge.record`      | 同一記錄的 JSON 形式                                   |
| `anima_merge.data_sha256` | 權重的雜湊，用於發現其他工具的改寫                     |
| `anima_merge.warnings`    | NaN 或 Inf、被限制到最大值的數值、無法與檔案對應的權重 |

只記錄檔名，不記錄資料夾路徑。關閉開關後不寫入歷史、工作流程和提示詞，但仍寫入警告。

歷史無法告知的內容：LoRA 的名稱（只有變動的張量數量，以及隨修補不同而不同的 ID）、載入器未記錄檔案路徑的模型
來源，以及被會清除中繼資料的工具刪掉的內容。

## NaN 與 Inf

含有 NaN 或 Inf 的模型**照常合併**。受影響的值維持 NaN 或 Inf，主控台會列出相關張量，儲存的檔案帶有警告。
滑桿為 `0.0` 或 `1.0` 時原樣複製對應一側，另一側的 NaN 或 Inf 不會擴散。

## 相容性

- Anima 與 Anima，或 Cosmos Predict 2 2B 與 Cosmos Predict 2 2B。節點所支援的 28、40、52 層世代可以混合
  （見[合併不同世代的模型](#合併不同世代的模型)）。
- 模型類別、權重名稱和形狀必須完全一致，否則節點會停止並說明差異。這也包括 Anima 與 Predict 2 的組合以及 14B 模型。
- FP32、FP16、BF16 和 FP8（包括 ComfyUI 的量化格式）可任意組合。以自有格式儲存權重的載入器（如 GGUF）未經測試。
- 只處理擴散模型權重，不更動文字編碼器和 VAE。
- Linux 需要 glibc 2.28 或更新版本，macOS 需要 11 或更新版本。支援 Python 3.12 至 3.15（含 3.15 的自由執行緒版）。
  合併全部在 CPU 上進行。
- 節點名稱、滑桿名稱、記錄訊息、錯誤訊息和檔案中繼資料皆為英文。

### 驗證情況

| 平台                                     | 驗證方式                                                                   |
| ---------------------------------------- | -------------------------------------------------------------------------- |
| **Intel / AMD x86_64**（Linux、Windows） | **已驗證**：每次建置都用 ComfyUI 執行完整測試，並已在真實的 ComfyUI 中確認 |
| Linux aarch64、Apple Silicon             | 每次建置都用 ComfyUI 執行完整測試                                          |
| Intel Mac、Windows ARM64                 | 僅測試 Rust 核心（PyPI 上沒有適用的目前 PyTorch）                          |

## 從原始碼建置

僅在修改 Rust 程式碼時需要。請準備 [Rust](https://rustup.rs/) 和 Python 3.12 或更新版本。

```bash
rustup component add llvm-tools-preview                 # for profile-guided optimisation
python scripts/build_native.py                          # writes bin/<platform>/
python scripts/build_native.py --python-t python3.15t   # also the free-threaded binary
```

在 Linux 上還會執行 BOLT（`apt install bolt-23`，或使用 `--no-bolt` 略過）。

```bash
python -m pytest tests                                 # core tests
COMFYUI_PATH=/path/to/ComfyUI python -m pytest tests   # plus the node tests
```

## 技術設計

### 目錄結構

| 路徑                | 作用                                                        |
| ------------------- | ----------------------------------------------------------- |
| `rust/core`         | 型別轉換、統計量、係數、求值（不依賴 Python）               |
| `rust/py`           | PyO3 綁定（3.12+ 用 `abi3`，自由執行緒版 3.15+ 用 `abi3t`） |
| `nodes.py`          | 合併與儲存節點、相容性檢查                                  |
| `loader.py`         | 載入器節點，以及它交給合併節點的值                          |
| `architectures.py`  | 2B、2.9B、3.8B 的層結構及其對應關係                         |
| `tensors.py`        | 以來源張量組合表示的權重；ComfyUI 修補                      |
| `originals.py`      | 讀取並核對來源檔案中的權重                                  |
| `history.py`        | 合併記錄                                                    |
| `writer.py`         | 串流 safetensors 寫入                                       |
| `native.py`         | 選擇 `bin/` 中的二進位檔                                    |
| `web/js`, `locales` | 層說明與翻譯                                                |

張量以其 CPU 記憶體緩衝區的形式傳給 Rust，不做複製；Rust 計算時會釋放 GIL。

### 權重即運算式

合併後的權重儲存為 `Σ 係數 × 來源張量`。兩個運算式的合併仍是這樣的和：係數相乘，相同的來源張量相加。因此無論
合併多少次，都直接從原始值計算，只在最後捨入一次。

來源張量取自模型檔案（記憶體對映）；當兩者位元組相同或無法對應時使用記憶體中的張量。量化權重以 float64 還原。
被其他節點修補過（LoRA）的權重以 float64 求值，修補也以 float64 套用。

### 合併公式

設 `r` 為 model1 的占比：

- **線性：** `out = r·a + (1−r)·b`
- **Slerp：** 令 `θ = acos(a·b / |a||b|)`、`q = |b| / |a|`，
  `c1 = sin(rθ)/sin θ · (r + (1−r)q)`，`c2 = sin((1−r)θ)/sin θ · (r/q + (1−r))`，`out = c1·a + c2·b`。
  方向沿弧線移動，範數為 `r|a| + (1−r)|b|`。

絕不翻轉 `b` 的符號：`v` 與 `−v` 是不同的權重。範數以 2 的冪縮放後計算，不會上溢或下溢。

### 數值處理

- 所有支援的型別都能無損擴展到 float64。
- 只縮窄一次，採用四捨六入五成雙。BF16 和 FP16 經由「捨入到奇數」的 float32，避免 float64 → float32 → 16 位元的
  二次捨入。
- 超出目標型別範圍的有限值記為最大有限值，而不是 Inf。
- 比例 0 和 1 直接複製，不會出現 `0 × Inf`。
- 計算依固定大小分塊、依固定順序求和，且不使用融合乘加指令，因此結果與執行緒數和指令集無關。x86_64 上在執行時
  選擇 AVX2 或 AVX-512 版本。

### 與 ComfyUI 的整合

合併節點傳回兩個模型中較大者（一樣大時為 model1）的副本，其修補是延遲求值的權重轉接器。合併後的權重只在 ComfyUI 需要時（以該模型的型別）
產生並保留，避免低顯示記憶體模式每一步都重新計算。當其他節點以 float64 計算時，會得到 float64 值。
`ModelMergeSimple` 等核心節點可以使用合併結果。

儲存節點逐一把張量直接求值為目標型別並寫出。檔頭最後寫入預留空間，檔案完整後才使用最終名稱。

層說明是一個小型前端擴充，同時適用於經典畫布和 Nodes 2.0，且從不攔截指標事件。

### 記錄 ID

`f:` 是檔案 SHA-256 的開頭部分。`m:` 對方式、兩個父 ID 和全部比例取雜湊，`x:` 對父 ID 和修補取雜湊，`s:` 對父 ID
和資料型別取雜湊。相同的步驟得到相同的 ID，因此來自不同檔案的歷史可以乾淨地合併。

`e:` 表示儲存之後權重被其他工具改寫過的檔案，`u:` 表示無法依檔案確認的模型（ID 為隨機值，因此不會與其他模型
混為一談）。

### 發行建置

當原生程式碼變更時，[`build.yml`](.github/workflows/build.yml) 會在任何分支上執行：

| 平台                   | 最佳化                                                      |
| ---------------------- | ----------------------------------------------------------- |
| Linux x86_64 / aarch64 | fat LTO、PGO（在 `manylinux_2_28` 中）、BOLT                |
| macOS                  | fat LTO，Apple Silicon 與 Intel 分別做 PGO 後以 `lipo` 合併 |
| Windows x86_64 / ARM64 | fat LTO、PGO                                                |

BOLT 只支援 Linux 的二進位格式。二進位檔在各自平台測試後，連同 `SHA256SUMS`、`BUILD_INFO.json` 和建置來源證明
一起提交到 `bin/`：

BOLT 會改寫程式標頭，因此建置的最後會還原 `PT_GNU_STACK` 標頭。沒有它，glibc 2.41 及更新版本會拒絕載入該函式庫。Linux 工作在 Ubuntu 26.04 上執行並檢查這一點。

```bash
gh attestation verify bin/linux-x86_64/_anima_merge_core.abi3.so --repo rikunarita/ComfyUI-Anima-Merge-LayerWise-Slerp-Linear
```

Intel Mac 和 Windows on Arm 在 PyPI 上沒有目前版本的 PyTorch，因此只測試核心部分。

### 發佈

當 `main` 上 `pyproject.toml` 的 `version` 變更時，[`publish.yml`](.github/workflows/publish.yml) 會透過 [publish-node-action](https://github.com/Comfy-Org/publish-node-action) 發佈到 Comfy Registry。也可以手動執行；若 `bin/` 比原始碼舊則會停止。需要儲存庫密鑰 `REGISTRY_ACCESS_TOKEN`。

## 授權

[MIT](LICENSE)
