"""Writes the layer descriptions of the 2.9B and 3.8B nodes into web/js/layer_help.json.

The descriptions of the 2B blocks are written by hand (the ``AnimaMergeLayerWise20B`` entry of each language).
The other nodes get the same text for every block they inherit from 2B, and a short explanation for each block that
a later generation inserted. Run it again after changing the 2B texts or the tables in architectures.py:

    python scripts/generate_layer_help.py
"""

import importlib.util
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, "web", "js", "layer_help.json")
spec = importlib.util.spec_from_file_location("architectures", os.path.join(ROOT, "architectures.py"))
architectures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(architectures)

BASE_NODE = "AnimaMergeLayerWise20B"
NODES = {"20B": BASE_NODE, "29B": "AnimaMergeLayerWise29B", "38B": "AnimaMergeLayerWise38B"}

TEXTS = {
    "en": {
        "inherited": "Block {block} of the 2B model. {text}",
        "new_29": (
            "Added in 2.9B, between 2B blocks {before} and {after}. Used only when both models are 2.9B or larger; "
            "with a 2B model it is ignored and the larger model's weights are kept."
        ),
        "new_38": (
            "Added in 3.8B, between 2B blocks {before} and {after}. Used only when both models are 3.8B; "
            "with a smaller model it is ignored and the 3.8B weights are kept."
        ),
        "connector": (
            "The Semantic Connector bundled in Anima 3.8B v1.1 files (net.anima_v2_connector.*). Merged with this "
            "slider when both models have it, copied as it is when only one does. It is tied to the llm_adapter "
            "of the model it comes from: merging llm_adapter makes its quality anchor stale."
        ),
    },
    "ja": {
        "inherited": "2B モデルのブロック {block}。{text}",
        "new_29": (
            "2.9B で追加。2B のブロック {before} と {after} の間にあります。両方のモデルが 2.9B 以上のときだけ"
            "使われ、2B モデルとのマージでは無視され、大きいほうのモデルの重みがそのまま残ります。"
        ),
        "new_38": (
            "3.8B で追加。2B のブロック {before} と {after} の間にあります。両方のモデルが 3.8B のときだけ"
            "使われ、小さいモデルとのマージでは無視され、3.8B の重みがそのまま残ります。"
        ),
        "connector": (
            "Anima 3.8B v1.1 のファイルに同梱された Semantic Connector（net.anima_v2_connector.*）。両方のモデルに"
            "あればこの値でマージし、片方だけならそのままコピーします。由来モデルの llm_adapter と対になっており、"
            "llm_adapter をマージすると品質アンカーが合わなくなります。"
        ),
    },
    "zh": {
        "inherited": "2B 模型的第 {block} 层。{text}",
        "new_29": (
            "2.9B 新增，位于 2B 的第 {before} 层与第 {after} 层之间。仅当两个模型都是 2.9B 或更大时才使用；"
            "与 2B 模型合并时会被忽略，保留较大模型的权重。"
        ),
        "new_38": (
            "3.8B 新增，位于 2B 的第 {before} 层与第 {after} 层之间。仅当两个模型都是 3.8B 时才使用；"
            "与较小的模型合并时会被忽略，保留 3.8B 的权重。"
        ),
        "connector": (
            "Anima 3.8B v1.1 文件内置的 Semantic Connector（net.anima_v2_connector.*）。两个模型都有时按此值合并，"
            "只有一个模型有时原样复制。它与来源模型的 llm_adapter 配套：合并 llm_adapter 会使质量锚点失效。"
        ),
    },
    "zh-TW": {
        "inherited": "2B 模型的第 {block} 層。{text}",
        "new_29": (
            "2.9B 新增，位於 2B 的第 {before} 層與第 {after} 層之間。僅當兩個模型都是 2.9B 或更大時才使用；"
            "與 2B 模型合併時會被忽略，保留較大模型的權重。"
        ),
        "new_38": (
            "3.8B 新增，位於 2B 的第 {before} 層與第 {after} 層之間。僅當兩個模型都是 3.8B 時才使用；"
            "與較小的模型合併時會被忽略，保留 3.8B 的權重。"
        ),
        "connector": (
            "Anima 3.8B v1.1 檔案內建的 Semantic Connector（net.anima_v2_connector.*）。兩個模型都有時按此值合併，"
            "只有一個模型有時原樣複製。它與來源模型的 llm_adapter 配套：合併 llm_adapter 會使品質錨點失效。"
        ),
    },
}


def origin(count, block):
    """``("old", 2B block)`` or ``("new_29" / "new_38", 2B blocks before and after it)`` for ``block`` of a node."""
    if count == 28:
        return "old", block
    if count == 40:
        if block in architectures.INSERTED[40]:
            return "new_29", neighbours(28, 40, block)
        return "old", {v: k for k, v in architectures.block_map(28, 40).items()}[block]
    if block in architectures.INSERTED[52]:
        return "new_38", neighbours(28, 52, block)
    previous = {v: k for k, v in architectures.block_map(40, 52).items()}[block]  # the block in the 2.9B model
    if previous in architectures.INSERTED[40]:
        return "new_29", neighbours(28, 40, previous)
    return "old", {v: k for k, v in architectures.block_map(28, 40).items()}[previous]


def neighbours(source, target, block):
    """The 2B blocks next to ``block`` of a ``target``-block model."""
    mapping = architectures.block_map(source, target)
    before = max(i for i, j in mapping.items() if j < block)
    after = min(i for i, j in mapping.items() if j > block)
    return before, after


def layers_of(language, base, key):
    arch = architectures.ARCHITECTURES[key]
    templates = TEXTS[language]
    result = {}
    for group in arch.groups:
        if group == architectures.CONNECTOR_GROUP:
            result[group] = templates["connector"]
        elif not group.startswith("blocks."):
            result[group] = base[group]
        else:
            result[group] = block_text(templates, base, key, arch.blocks, int(group.split(".")[1]))
    return result


def block_text(templates, base, key, count, block):
    kind, detail = origin(count, block)
    if kind != "old":
        return templates[kind].format(before=detail[0], after=detail[1])
    text = base[f"blocks.{detail}."]
    return text if key == "20B" else templates["inherited"].format(block=detail, text=text)


def main():
    with open(PATH, encoding="utf-8") as file:
        data = json.load(file)
    for language, entry in data.items():
        base = entry["nodes"][BASE_NODE] if "nodes" in entry else entry["layers"]  # the old file had one layer list
        entry.pop("layers", None)
        entry["nodes"] = {node: layers_of(language, base, key) for key, node in NODES.items()}
    with open(PATH, "w", encoding="utf-8", newline="\n") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")


if __name__ == "__main__":
    main()
