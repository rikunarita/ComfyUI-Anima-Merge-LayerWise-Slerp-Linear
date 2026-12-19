"""ComfyUI nodes: merge Anima models layer by layer (Slerp or linear) and save the result."""

import json
import logging
import math
import os
from collections import Counter

import comfy.model_management
import comfy.utils
import folder_paths
import torch
from comfy.cli_args import args

from . import history, originals, tensors, writer
from .architectures import (
    ADAPTER_GROUP,
    ARCHITECTURES,
    CONNECTOR_GROUP,
    NON_BLOCK_GROUPS,
    block_map,
    block_of,
    inserted_blocks,
    translate,
)
from .loader import CATEGORY, PAIR, AnimaMergeLayerWiseLoader, ModelPair
from .native import core

PREFIX = "diffusion_model."
ATTACHMENT = "anima_merge"
# The weights of the Semantic Connector of Anima 3.8B v1.1 are bundled in the model file. Their names start
# with this prefix, unless the file says otherwise in its metadata.
FILE_CONNECTOR_PREFIX = "net.anima_v2_connector."
CONNECTOR_PREFIX_KEY = "anima_v2_connector_prefix"
QUANTIZATION_EXTRAS = (
    "comfy_quant",
    "weight_scale",
    "weight_scale_2",
    "input_scale",
    "pre_quant_scale",
    "weight_s_rel",
    "weight_s_channel",
    "scale_weight",
    "scale_input",
    "scaled_fp8",
)
SAVE_DTYPES = {"FP64": torch.float64, "FP32": torch.float32, "BF16": torch.bfloat16, "FP16": torch.float16}
TAG = "[Anima Merge Layer-wise]"


class Recipe:
    """What a merged model remembers: how to recompute each weight, and its history."""

    def __init__(self, weights, origin, extras=None, extra_metadata=None):
        self.weights = weights  # key -> the MergedWeight patch we added
        self.origin = origin  # history node
        # the connector weights: name without prefix -> (terms, linear). Always a dict, so that a merged model never
        # takes the connector of the file its patcher was cloned from.
        self.extras = {} if extras is None else extras
        self.extra_metadata = extra_metadata or {}


def quantization_extras(keys, weights):
    """Keys that only describe the quantization of another weight."""
    found = set()
    for key, weight in weights.items():
        if tensors.is_quantized(weight) or weight.dtype in (torch.float8_e4m3fn, torch.float8_e5m2):
            module = key.rsplit(".", 1)[0]
            found.update(f"{module}.{name}" for name in QUANTIZATION_EXTRAS)
    return found & set(keys)


def read_connector(path):
    """``({name without prefix: (terms, None)}, metadata)`` of the connector bundled in the file ``path``."""
    header, _ = history.read_header(path) if path else (None, 0)
    if not header:
        return {}, {}
    metadata = header.get("__metadata__")
    metadata = metadata if isinstance(metadata, dict) else {}
    prefix = metadata.get(CONNECTOR_PREFIX_KEY)
    prefix = prefix if isinstance(prefix, str) and prefix else FILE_CONNECTOR_PREFIX
    found = {}
    for name, entry in header.items():
        if name.startswith(prefix) and isinstance(entry, dict) and entry.get("dtype") in tensors.HEADER_DTYPES:
            leaf = tensors.FileTensor(path, name, entry["shape"], tensors.HEADER_DTYPES[entry["dtype"]])
            found[name[len(prefix) :]] = (((1.0, leaf),), None)
    if not found:
        return {}, {}
    kept = {key: value for key, value in metadata.items() if key == "architecture" or key.startswith("anima_v2_")}
    kept[CONNECTOR_PREFIX_KEY] = prefix
    return found, kept


class Model:
    """The diffusion weights of a ComfyUI MODEL."""

    def __init__(self, patcher):
        self.patcher = patcher
        path = history.source_of(patcher).path
        self.path = path
        file = originals.SourceFile(path) if path else None
        self.label = os.path.basename(path) if path else "a model that was not loaded from a file"
        self.file_readable = file is not None and file.readable
        self.recipe = patcher.get_attachment(ATTACHMENT)
        state = patcher.model_state_dict(filter_prefix=PREFIX)
        self.weights, self.leaves, self.buffers = {}, {}, {}
        for key in state:
            if key.startswith(PREFIX + CONNECTOR_GROUP):
                continue  # a loader that instantiated the connector: its weights are taken from the file
            if key.endswith(tuple("." + name for name in QUANTIZATION_EXTRAS)):
                self.buffers[key] = state[key]
                continue
            try:
                weight, leaf = tensors.source(patcher, key, file, self.label)
            except AttributeError:
                self.buffers[key] = state[key]
                continue
            if weight.is_floating_point() or tensors.is_quantized(weight):
                self.weights[key], self.leaves[key] = weight, leaf
            else:
                self.buffers[key] = weight
        for key in quantization_extras(self.buffers, self.weights):
            del self.buffers[key]
        self.changes = {}  # key -> patches another node added

    def connector(self):
        """``({name without prefix: (terms, linear)}, metadata)`` of the bundled connector, if there is one."""
        if self.recipe:
            return self.recipe.extras, self.recipe.extra_metadata
        return read_connector(self.path)

    def terms(self, key):
        """``key`` as it currently is, expressed in source tensors."""
        patches = self.patcher.patches.get(key, [])
        terms = ((1.0, self.leaves[key]),)
        merged = self.recipe.weights.get(key) if self.recipe else None
        if merged is not None:
            for index, patch in enumerate(patches):
                if patch[1] is merged:
                    terms, patches = merged.terms, patches[index + 1 :]
                    break
        if patches:
            self.changes[key] = patches
            return ((1.0, tensors.Patched(terms, patches, key)),)
        return terms

    def linear_fallback(self, key, terms):
        """The linear merge to use if the Slerp ``terms`` do not fit the saved type."""
        merged = self.recipe.weights.get(key) if self.recipe else None
        return merged.linear if merged is not None and terms is merged.terms else None

    def origin(self):
        if self.recipe:
            node = self.recipe.origin
        else:
            node = history.source_of(self.patcher)
            # a readable file whose weights are not the ones in memory is not this model
            node.differs = self.file_readable and any(
                getattr(leaf, "unverified", None) for leaf in self.leaves.values()
            )
        if not self.changes:
            return node
        changes = dict(self.changes)
        return history.Modified(node, len(changes), lambda: tensors.digest(changes))


def block_total(model):
    """The number of blocks of ``model``, or None if its block numbers are not 0, 1, 2, ..."""
    found = {index for key in model.weights if (index := block_of(key[len(PREFIX) :])) is not None}
    return len(found) if found == set(range(len(found))) else None


class Layout:
    """How the weights of two models correspond: the larger model is the base, the smaller one is matched to it."""

    def __init__(self, base_is_first, base, small, counterpart):
        self.base_is_first = base_is_first
        self.base = base
        self.small = small
        self.counterpart = counterpart  # base key -> key of the same weight in the smaller model
        self.base_blocks = block_total(base)
        self.small_blocks = block_total(small)


def plan_layout(arch, first, second):
    """Match the weights of both models, or raise if they cannot be merged by the node of ``arch``."""
    class1 = type(first.patcher.model.diffusion_model)
    class2 = type(second.patcher.model.diffusion_model)
    problems = []
    if class1 is not class2:
        problems.append(f"model classes differ: {class1.__name__} and {class2.__name__}")
    counts = {}
    accepted = ", ".join(str(count) for count in arch.accepted)
    for label, model in (("model1", first), ("model2", second)):
        names = [key[len(PREFIX) :] for key in model.weights]
        missing = [group for group in NON_BLOCK_GROUPS if not any(n.startswith(group) for n in names)]
        counts[label] = block_total(model)
        if missing:
            problems.append(f"{label} is not an Anima or Cosmos Predict 2 model (missing {missing[0]})")
        elif counts[label] not in arch.accepted:
            have = "block numbers that are not consecutive" if counts[label] is None else f"{counts[label]} blocks"
            problems.append(f"{label} has {have}; the {arch.label} node merges models with {accepted} blocks")
    if problems:
        raise ValueError(f"{TAG} These models cannot be merged:\n- " + "\n- ".join(problems))

    base_is_first = counts["model1"] >= counts["model2"]
    base, small = (first, second) if base_is_first else (second, first)
    base_label, small_label = ("model1", "model2") if base_is_first else ("model2", "model1")
    mapping = block_map(counts[small_label], counts[base_label])
    translated = {PREFIX + translate(key[len(PREFIX) :], mapping): key for key in small.weights}
    counterpart = {key: translated[key] for key in base.weights if key in translated}
    new_blocks = set(inserted_blocks(counts[small_label], counts[base_label]))

    only_small = sorted(key for key in translated if key not in base.weights)
    only_base = sorted(
        key
        for key in base.weights
        if key not in translated and block_of(key[len(PREFIX) :]) not in new_blocks  # the new blocks are expected
    )
    if only_small:
        problems.append(f"{len(only_small)} weights exist only in {small_label}, e.g. {translated[only_small[0]]}")
    if only_base:
        problems.append(f"{len(only_base)} weights exist only in {base_label}, e.g. {only_base[0]}")
    shapes = [key for key, other in counterpart.items() if base.weights[key].shape != small.weights[other].shape]
    if shapes:
        key = shapes[0]
        problems.append(
            f"{len(shapes)} weights differ in shape, e.g. {key}: "
            f"{tuple(base.weights[key].shape)} and {tuple(small.weights[counterpart[key]].shape)}"
        )
    if problems:
        raise ValueError(f"{TAG} These models cannot be merged:\n- " + "\n- ".join(problems))
    return Layout(base_is_first, base, small, counterpart)


def check_ratios(ratios):
    for name, value in ratios.items():
        if not isinstance(value, (int, float)) or not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError(f"{TAG} {name} must be a finite number between 0.0 and 1.0, got {value!r}")


def merged_dtype(weight):
    """Type of the in-memory result: the base model's own, float32 if it is quantized."""
    if tensors.is_quantized(weight) or weight.dtype not in tensors.DTYPE_NAMES:
        return torch.float32
    return weight.dtype


def warn_non_finite(label, counts):
    if counts:
        nan = sum(c[0] for c in counts.values())
        inf = sum(c[1] for c in counts.values())
        logging.warning(
            "%s %s contains %d NaN and %d Inf values in %d tensors (e.g. %s). Merging anyway; "
            "the affected values stay NaN/Inf.",
            TAG,
            label,
            nan,
            inf,
            len(counts),
            next(iter(counts)),
        )


def slider_group(name, node_blocks):
    """The slider that governs the weight ``name``; ``node_blocks`` maps its block to the node's numbering."""
    index = block_of(name)
    if index is not None:
        return f"blocks.{node_blocks[index]}."
    return next((group for group in (*NON_BLOCK_GROUPS, ADAPTER_GROUP) if name.startswith(group)), None)


class AnimaMergeLayerWiseBase:
    """Merge two Anima models. Each value is model1's share: 1.0 = model1, 0.0 = model2."""

    ARCH = None
    CATEGORY = CATEGORY
    RETURN_TYPES = ("MODEL",)
    OUTPUT_TOOLTIPS = ("The merged model, with the layers of the larger of the two models.",)
    FUNCTION = "merge"

    @classmethod
    def INPUT_TYPES(cls):
        ratio = ("FLOAT", {"default": 1.0, "min": 0.0, "max": 1.0, "step": 0.01})
        return {
            "required": {
                "models": (PAIR, {"tooltip": "Model 1 and model 2, from the Anima Merge Layer-wise Loader."}),
                "merge_mode": (
                    ["slerp", "linear"],
                    {"tooltip": "slerp: interpolate direction and norm per tensor. linear: weighted average."},
                ),
                **dict.fromkeys(cls.ARCH.groups, ratio),
            }
        }

    def merge_connector(self, native, first, second, ratio, merge_mode, bad):
        """Merge the connector weights bundled in the two files: ``(extras, metadata, metadata comes from model1)``."""
        extras1, metadata1 = first.connector()
        extras2, metadata2 = second.connector()
        if not extras1 and not extras2:
            return {}, {}, True
        extras = {}
        for name in dict.fromkeys([*extras1, *extras2]):
            one, other = extras1.get(name), extras2.get(name)
            if one is None or other is None:
                extras[name] = one or other  # only one model has it: copied
                continue
            (terms1, _), (terms2, _) = one, other
            leaf1, leaf2 = terms1[0][1], terms2[0][1]
            if tensors.shape_of(terms1) != tensors.shape_of(terms2):
                raise ValueError(
                    f"{TAG} These models cannot be merged:\n- the connector weight {name} differs in shape"
                )
            if not leaf1.dtype.is_floating_point or not leaf2.dtype.is_floating_point:
                extras[name] = one  # not a weight (a counter, say): model1's
                continue
            dtype = merged_dtype(torch.empty(0, dtype=leaf1.dtype))
            matrix = len(tensors.shape_of(terms1)) > 1
            method, c1, c2, nan1, inf1, nan2, inf2 = native.plan_merge(
                tensors.specs(terms1),
                tensors.specs(terms2),
                float(ratio),
                merge_mode,
                matrix,
                tensors.DTYPE_NAMES[dtype],
            )
            if nan1 or inf1 or nan2 or inf2:
                bad[f"{CONNECTOR_GROUP}{name}"] = (nan1 + nan2, inf1 + inf2)
            if method == "copy_model1":
                extras[name] = one
                continue
            linear = tensors.combine(terms1, terms2, ratio, 1.0 - ratio) if method == "slerp" else None
            extras[name] = (tensors.combine(terms1, terms2, c1, c2), linear)
        from_first = bool(extras1)
        return extras, metadata1 if from_first else metadata2, from_first

    def merge(self, models, merge_mode, **ratios):
        arch = self.ARCH
        if not isinstance(models, ModelPair):
            raise ValueError(f"{TAG} connect the output of the Anima Merge Layer-wise Loader to the models input")
        if merge_mode not in ("slerp", "linear"):
            raise ValueError(f"{TAG} unknown merge_mode: {merge_mode}")
        ratios = {group: ratios.get(group, 1.0) for group in arch.groups}
        check_ratios(ratios)
        native = core()

        first, second = Model(models.model1), Model(models.model2)
        layout = plan_layout(arch, first, second)
        base, small = layout.base, layout.small
        node_blocks = block_map(layout.base_blocks, arch.blocks)

        merged = (models.model1 if layout.base_is_first else models.model2).clone()
        weights = dict(base.recipe.weights) if base.recipe else {}
        methods, bad1, bad2 = Counter(), {}, {}
        unmatched1, unmatched2 = Counter(), Counter()
        patches = {}
        effective = {}  # the sliders that merged something
        progress = comfy.utils.ProgressBar(len(base.weights))

        for key in base.weights:
            comfy.model_management.throw_exception_if_processing_interrupted()
            other = layout.counterpart.get(key)
            if other is None:  # a block only the larger model has: it keeps its own weights
                progress.update(1)
                continue
            name = key[len(PREFIX) :]
            group = slider_group(name, node_blocks)
            ratio = ratios[group] if group else 1.0
            if group:
                effective[group] = ratio
            terms_base, terms_small = base.terms(key), small.terms(other)
            terms1, terms2 = (terms_base, terms_small) if layout.base_is_first else (terms_small, terms_base)

            dtype = merged_dtype(base.weights[key])
            specs1, specs2 = tensors.specs(terms1), tensors.specs(terms2)
            unmatched1.update(set(tensors.unverified(terms1)))
            unmatched2.update(set(tensors.unverified(terms2)))
            method, c1, c2, nan1, inf1, nan2, inf2 = native.plan_merge(
                specs1, specs2, float(ratio), merge_mode, len(base.weights[key].shape) > 1, tensors.DTYPE_NAMES[dtype]
            )
            methods[method] += 1
            if nan1 or inf1:
                bad1[name] = (nan1, inf1)
            if nan2 or inf2:
                bad2[name] = (nan2, inf2)
            if method == "linear_overflow":
                logging.warning(
                    "%s %s: the Slerp result does not fit in %s, used linear interpolation", TAG, name, dtype
                )
            # the base model's weight stays as it is when the result is exactly that weight
            keeps = method == "copy_model1" if layout.base_is_first else (c1 == 0.0 and c2 == 1.0)
            if not keeps:
                linear = tensors.combine(terms1, terms2, ratio, 1.0 - ratio) if method == "slerp" else None
                patches[key] = weights[key] = tensors.MergedWeight(
                    tensors.combine(terms1, terms2, c1, c2), dtype, linear
                )
            progress.update(1)

        extras, extra_metadata = {}, {}
        if arch.connector:
            extras, extra_metadata, from_first = self.merge_connector(
                native, first, second, ratios[CONNECTOR_GROUP], merge_mode, bad1
            )
            if extras and all(name in first.connector()[0] and name in second.connector()[0] for name in extras):
                effective[CONNECTOR_GROUP] = ratios[CONNECTOR_GROUP]
            if extras and ADAPTER_GROUP in effective and ratios[ADAPTER_GROUP] != (1.0 if from_first else 0.0):
                logging.warning(
                    "%s llm_adapter was merged, but the connector depends on the llm_adapter of the model it comes "
                    "from. Its quality anchor no longer matches, so the connector may work worse.",
                    TAG,
                )

        # one call: add_patches walks the whole model every time
        for key in patches:
            merged.patches[key] = []  # the merged weight replaces whatever the base model had applied
        merged.add_patches(patches, 1.0, 1.0)

        warn_non_finite("model1", bad1)
        warn_non_finite("model2", bad2)
        for label, counts in (("model1", unmatched1), ("model2", unmatched2)):
            if counts:
                logging.warning("%s %s: %s", TAG, label, describe_unmatched(counts))
        origin = history.Merge(merge_mode, effective, first.origin(), second.origin())
        merged.set_attachments(ATTACHMENT, Recipe(weights, origin, extras, extra_metadata))
        logging.info(
            "%s merged %d tensors (%d blocks and %d blocks, %d blocks in the result): %s",
            TAG,
            len(layout.counterpart),
            layout.base_blocks,
            layout.small_blocks,
            layout.base_blocks,
            ", ".join(f"{method} {count}" for method, count in sorted(methods.items())),
        )
        return (merged,)


class AnimaMergeLayerWise20B(AnimaMergeLayerWiseBase):
    ARCH = ARCHITECTURES["20B"]
    OUTPUT_TOOLTIPS = ("The merged model.",)
    DESCRIPTION = (
        "Merge two Anima (or Cosmos Predict 2 2B) models, 28 blocks, with Slerp or linear interpolation layer by "
        "layer. Each value is the share of model1: 1.0 keeps model1, 0.0 takes model2."
    )


class AnimaMergeLayerWise29B(AnimaMergeLayerWiseBase):
    ARCH = ARCHITECTURES["29B"]
    DESCRIPTION = (
        "Merge two Anima 2.9B models (40 blocks), or a 2.9B model and a 2B model, with Slerp or linear "
        "interpolation layer by layer. The blocks of a 2B model are matched to the 2.9B blocks with the same "
        "weights; the 12 blocks that 2B lacks keep the weights of the 2.9B model, and their sliders are ignored. "
        "Each value is the share of model1: 1.0 keeps model1, 0.0 takes model2."
    )


class AnimaMergeLayerWise38B(AnimaMergeLayerWiseBase):
    ARCH = ARCHITECTURES["38B"]
    DESCRIPTION = (
        "Merge two Anima 3.8B models (52 blocks), or a 3.8B model and a 2.9B or 2B model, with Slerp or linear "
        "interpolation layer by layer. The blocks of a smaller model are matched to the 3.8B blocks with the same "
        "weights; the blocks it lacks keep the weights of the 3.8B model, and their sliders are ignored. The "
        "Semantic Connector bundled in 3.8B v1.1 files is merged with its own slider, or copied if only one model "
        "has it. Each value is the share of model1: 1.0 keeps model1, 0.0 takes model2."
    )


class AnimaMergeLayerWiseSave:
    """Save the model, recomputing merged weights from their sources in float64."""

    DESCRIPTION = (
        "Save an Anima diffusion model. Merged weights are recomputed in float64 from the source "
        "models and rounded once to the chosen type."
    )
    CATEGORY = CATEGORY
    RETURN_TYPES = ()
    FUNCTION = "save"
    OUTPUT_NODE = True

    def __init__(self):
        self.output_dir = folder_paths.get_output_directory()

    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {
                "model": ("MODEL", {"tooltip": "The model to save."}),
                "filename_prefix": (
                    "STRING",
                    {
                        "default": "diffusion_models/anima_merge",
                        "tooltip": "File name prefix inside the output folder.",
                    },
                ),
                "save_dtype": (
                    list(SAVE_DTYPES),
                    {
                        "default": "BF16",
                        "tooltip": "Number type of the saved file. BF16 is the type of the official Anima models.",
                    },
                ),
                "record_metadata": (
                    "BOOLEAN",
                    {
                        "default": True,
                        "label_on": "ON",
                        "label_off": "OFF",
                        "tooltip": "Write the merge history and the workflow into the file.",
                    },
                ),
            },
            "hidden": {"prompt": "PROMPT", "extra_pnginfo": "EXTRA_PNGINFO"},
        }

    def save(self, model, filename_prefix, save_dtype="BF16", record_metadata=True, prompt=None, extra_pnginfo=None):
        if save_dtype not in SAVE_DTYPES:
            raise ValueError(f"{TAG} unknown save_dtype: {save_dtype}")
        dtype = SAVE_DTYPES[save_dtype]
        core()
        source = Model(model)
        extras, extra_metadata = source.connector()
        folder, filename, counter, _subfolder, _ = folder_paths.get_save_image_path(filename_prefix, self.output_dir)
        filename = f"{filename}_{counter:05}_.safetensors"

        # let ComfyUI decide the key names, using placeholders instead of weights
        keys = list(source.weights) + list(source.buffers)
        placeholders = {key[len(PREFIX) :]: torch.empty(0) for key in keys}
        original = {id(value): PREFIX + name for name, value in placeholders.items()}
        renamed = model.model.state_dict_for_saving(dict(placeholders))
        names = {original[id(value)]: name for name, value in renamed.items() if id(value) in original}
        if len(names) != len(keys):
            raise RuntimeError(f"{TAG} this ComfyUI version renames weights in an unsupported way")

        non_finite, saturated, unmatched = {}, Counter(), Counter()
        progress = comfy.utils.ProgressBar(len(keys) + len(extras))

        def weight(label, terms, linear):
            def produce():
                comfy.model_management.throw_exception_if_processing_interrupted()
                out, nan, inf, clamped = tensors.materialize(terms, dtype)
                if clamped and linear:
                    # the Slerp result does not fit the saved type: the linear one may
                    other = tensors.materialize(linear, dtype)
                    if other[3] < clamped:
                        out, nan, inf, clamped = other
                        logging.warning(
                            "%s %s: the Slerp result does not fit in %s, saved the linear interpolation",
                            TAG,
                            label,
                            save_dtype,
                        )
                unmatched.update(set(tensors.unverified(terms)))
                if nan or inf:
                    non_finite[label] = (nan, inf)
                if clamped:
                    saturated[label] = clamped
                progress.update(1)
                return out

            return produce

        entries = []
        for key in source.weights:
            terms = source.terms(key)
            produce = weight(names[key], terms, source.linear_fallback(key, terms))
            entries.append((names[key], dtype, source.weights[key].shape, produce))
        entries += [
            (names[key], value.dtype, value.shape, lambda value=value: tensors.on_cpu(value))
            for key, value in source.buffers.items()
        ]
        entries += [
            (name, value.dtype, value.shape, lambda value=value: value)
            for name, value in renamed.items()
            if id(value) not in original
        ]

        # the connector of Anima 3.8B v1.1, under the names it has in the file it came from
        connector_prefix = extra_metadata.get(CONNECTOR_PREFIX_KEY, FILE_CONNECTOR_PREFIX)
        taken = {entry[0] for entry in entries}
        for suffix, (terms, linear) in extras.items():
            name = connector_prefix + suffix
            if name in taken:
                raise RuntimeError(f"{TAG} the connector weight {name} has the same name as another weight")
            leaf = terms[0][1]
            if leaf.dtype.is_floating_point:
                entries.append((name, dtype, tensors.shape_of(terms), weight(name, terms, linear)))
            else:
                entries.append((name, leaf.dtype, leaf.shape, lambda leaf=leaf: leaf.tensor))

        base = {}
        if record_metadata:
            records = {}
            head = history.resolve(source.origin(), records)
            head = history.add_save(records, head, save_dtype, filename)
            base = history.metadata(records, head)
            if not args.disable_metadata:
                if prompt is not None:
                    base["prompt"] = json.dumps(prompt)
                for key, value in (extra_pnginfo or {}).items():
                    base[key] = json.dumps(value)

        def metadata(data_sha256):
            # the connector entries describe the file, not the history: they are written even without it
            result = {"format": "pt", **extra_metadata, **base}
            if record_metadata:
                result[history.DATA_HASH_KEY] = data_sha256
            warnings = describe_problems(non_finite, saturated, unmatched, save_dtype)
            if warnings:
                logging.warning("%s %s: %s", TAG, filename, warnings)
                result["anima_merge.warnings"] = warnings
            return result

        path = os.path.join(folder, filename)
        writer.write(path, entries, metadata, len(json.dumps({**extra_metadata, **base}).encode()) + 16384)
        logging.info("%s saved %s (%s)", TAG, path, save_dtype)
        return {}


def describe_unmatched(counts):
    """Text about weights that could not be taken from their file; its length is bounded."""
    examples = ", ".join(f"{name[:100]}: {count}" for name, count in counts.most_common(5))
    return (
        f"{sum(counts.values())} weights could not be matched to their source file ({examples}) and were "
        "used as ComfyUI held them in memory, which may be less precise than the file."
    )


def describe_problems(non_finite, saturated, unmatched, save_dtype):
    """Text for the warnings entry; its length is bounded."""
    lines = []
    if non_finite:
        nan = sum(c[0] for c in non_finite.values())
        inf = sum(c[1] for c in non_finite.values())
        examples = ", ".join(name[:200] for name in list(non_finite)[:5])
        lines.append(
            f"WARNING: this model contains NaN or Inf values ({nan} NaN, {inf} Inf in "
            f"{len(non_finite)} tensors, e.g. {examples}). It may produce broken images."
        )
    if saturated:
        lines.append(
            f"{sum(saturated.values())} values in {len(saturated)} tensors were beyond the "
            f"{save_dtype} range and were stored as the largest finite value."
        )
    if unmatched:
        lines.append(describe_unmatched(unmatched))
    return "\n".join(lines)


NODE_CLASS_MAPPINGS = {
    "AnimaMergeLayerWiseLoader": AnimaMergeLayerWiseLoader,
    "AnimaMergeLayerWise20B": AnimaMergeLayerWise20B,
    "AnimaMergeLayerWise29B": AnimaMergeLayerWise29B,
    "AnimaMergeLayerWise38B": AnimaMergeLayerWise38B,
    "AnimaMergeLayerWiseSave": AnimaMergeLayerWiseSave,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "AnimaMergeLayerWiseLoader": "Anima Merge Layer-wise Loader",
    "AnimaMergeLayerWise20B": "Anima Merge Layer-wise 2B (Slerp / Linear)",
    "AnimaMergeLayerWise29B": "Anima Merge Layer-wise 2.9B (Slerp / Linear)",
    "AnimaMergeLayerWise38B": "Anima Merge Layer-wise 3.8B (Slerp / Linear)",
    "AnimaMergeLayerWiseSave": "Anima Merge Layer-wise Save",
}
