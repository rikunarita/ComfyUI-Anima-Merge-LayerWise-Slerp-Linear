"""The loader node: the two models of a merge, in the one value the merge nodes take."""

import comfy.sd
import folder_paths
import torch

from . import history

# ComfyUI splits a category at "/", which would cut "(Slerp / Linear)" in two folders, so the name
# uses U+2215 DIVISION SLASH, a character that looks the same
CATEGORY = "Anima Merge Layer-wise (Slerp \u2215 Linear)"
PAIR = "ANIMA_MERGE_MODELS"
DTYPES = ["as_stored", "default"]
STORED = {"F32": torch.float32, "F16": torch.float16, "BF16": torch.bfloat16}
ANCHOR = "x_embedder.proj.1.weight"  # every Anima file has this weight once
NO_FILES = "(no files in models/diffusion_models)"


class ModelPair:
    """The two models to merge. This is what travels between the loader and a merge node."""

    def __init__(self, model1, model2):
        self.model1 = model1
        self.model2 = model2


def stored_dtype(path):
    """The type the weights of a safetensors file are stored in, if it is FP32, FP16 or BF16."""
    header, _ = history.read_header(path)
    if not header:
        return None
    for name, entry in header.items():
        if name.endswith(ANCHOR) and isinstance(entry, dict):
            return STORED.get(entry.get("dtype"))
    return None


def load_file(name, dtype):
    path = folder_paths.get_full_path("diffusion_models", name)
    if path is None:
        raise FileNotFoundError(f"[Anima Merge] model file not found in models/diffusion_models: {name}")
    options = {}
    if dtype == "as_stored" and (stored := stored_dtype(path)):
        options["dtype"] = stored
    return comfy.sd.load_diffusion_model(path, model_options=options)


class AnimaMergeLayerWiseLoader:
    """Load the two models of a merge."""

    DESCRIPTION = (
        "Load the two models to merge, and hand them to a merge node as one value. Each can come from a file or "
        "from a MODEL input (a merge result, a model with a LoRA)."
    )
    CATEGORY = CATEGORY
    RETURN_TYPES = (PAIR,)
    RETURN_NAMES = ("models",)
    OUTPUT_TOOLTIPS = ("Model 1 and model 2, for the merge node.",)
    FUNCTION = "load"

    @classmethod
    def INPUT_TYPES(cls):
        files = folder_paths.get_filename_list("diffusion_models") or [NO_FILES]
        dtype = (
            DTYPES,
            {
                "default": "as_stored",
                "tooltip": (
                    "as_stored: keep the type of the file (FP32 files need twice the memory of BF16 files). "
                    "default: the type ComfyUI picks for your device."
                ),
            },
        )
        return {
            "required": {
                "model1": (
                    files,
                    {"tooltip": "Model 1 (kept at slider value 1.0). Ignored while model1_input is connected."},
                ),
                "model1_dtype": dtype,
                "model2": (
                    files,
                    {"tooltip": "Model 2 (taken at slider value 0.0). Ignored while model2_input is connected."},
                ),
                "model2_dtype": dtype,
            },
            "optional": {
                "model1_input": ("MODEL", {"tooltip": "Use this model as model 1 instead of the file."}),
                "model2_input": ("MODEL", {"tooltip": "Use this model as model 2 instead of the file."}),
            },
        }

    def load(self, model1, model1_dtype, model2, model2_dtype, model1_input=None, model2_input=None):
        first = model1_input if model1_input is not None else load_file(model1, model1_dtype)
        second = model2_input if model2_input is not None else load_file(model2, model2_dtype)
        return (ModelPair(first, second),)
