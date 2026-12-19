"""The block layouts of the Anima models and how they map onto each other.

Each generation was made by inserting 12 new blocks between the blocks of the previous one:

    Anima 2B    28 blocks
    Anima 2.9B  40 blocks  (the 2B blocks plus 12 inserted ones)
    Anima 3.8B  52 blocks  (the 2.9B blocks plus 12 inserted ones)

Block indices therefore shift from generation to generation. The merge nodes use these tables to put a
block of a smaller model next to the block of a larger model that holds the same weights.

Sources of the tables:

- 2B to 2.9B: the ``expand_manifest.json`` published with Anima-2.9B
  (https://huggingface.co/Gazingstars123/Anima-2.9B).
- 2.9B to 3.8B: no manifest is published. The positions were found independently by comparing the weights of
  the two checkpoints block by block in https://github.com/INuBq8/ComfyUI-Anima-LoRA-ControlNet-Patch (exact tensor
  equality) and https://github.com/brahianrosswill/ComfyUI-Anima-Remap (cosine similarity), with the same result.

This module imports nothing from ComfyUI, so it can be tested alone.
"""

import re
from dataclasses import dataclass

# positions of the inserted blocks, in the numbering of the expanded model
INSERTED = {
    40: (2, 5, 8, 11, 14, 17, 21, 24, 27, 30, 33, 36),
    52: (3, 7, 11, 15, 19, 23, 27, 31, 35, 39, 43, 47),
}
PREVIOUS = {40: 28, 52: 40}
BLOCK_KEY = re.compile(r"blocks\.(\d+)\.(.*)", re.DOTALL)

NON_BLOCK_GROUPS = ("x_embedder.", "t_embedder.", "t_embedding_norm.", "final_layer.")
ADAPTER_GROUP = "llm_adapter."
# Anima 3.8B v1.1 files carry the weights of the Qwen3.5 "Semantic Connector v2" next to the diffusion model
CONNECTOR_GROUP = "anima_v2_connector."


@dataclass(frozen=True)
class Architecture:
    """One generation: the node that merges it, and the generations it also accepts."""

    key: str  # "20B", "29B", "38B": the end of the node id
    blocks: int
    label: str  # as shown to the user
    connector: bool = False  # has a slider for the connector weights

    @property
    def accepted(self):
        """Block counts of the models this node can merge: its own and every earlier generation."""
        return tuple(count for count in COUNTS if count <= self.blocks)

    @property
    def groups(self):
        """The sliders, in the order they are shown."""
        blocks = [f"blocks.{i}." for i in range(self.blocks)]
        groups = [*NON_BLOCK_GROUPS[:3], *blocks, NON_BLOCK_GROUPS[3], ADAPTER_GROUP]
        return [*groups, CONNECTOR_GROUP] if self.connector else groups


COUNTS = (28, 40, 52)
ARCHITECTURES = {
    "20B": Architecture("20B", 28, "2B"),
    "29B": Architecture("29B", 40, "2.9B"),
    "38B": Architecture("38B", 52, "3.8B", connector=True),
}


def kept(count):
    """Indices of the blocks of an expanded model that come from the previous generation, in order."""
    return [i for i in range(count) if i not in INSERTED[count]]


def block_map(source, target):
    """``{block of a model with `source` blocks: the same block in a model with `target` blocks}``."""
    if source not in COUNTS or target not in COUNTS or source > target:
        raise ValueError(f"no block mapping from {source} to {target} blocks")
    mapping = {i: i for i in range(source)}
    count = source
    while count < target:
        count = next(larger for larger, smaller in PREVIOUS.items() if smaller == count)
        step = dict(zip(range(len(kept(count))), kept(count), strict=True))
        mapping = {i: step[j] for i, j in mapping.items()}
    return mapping


def inserted_blocks(source, target):
    """Blocks of a `target`-block model that a `source`-block model does not have."""
    return sorted(set(range(target)) - set(block_map(source, target).values()))


def translate(name, mapping):
    """``name`` (``blocks.3.mlp.layer1.weight``) with its block index looked up in ``mapping``."""
    found = BLOCK_KEY.fullmatch(name)
    if not found:
        return name
    return f"blocks.{mapping[int(found.group(1))]}.{found.group(2)}"


def block_of(name):
    """The block index in ``name``, or None for weights outside the blocks."""
    found = BLOCK_KEY.fullmatch(name)
    return int(found.group(1)) if found else None
