"""The 2.9B and 3.8B merge nodes inside a real ComfyUI, with small models of the real Anima class.

The models have the block counts of the real ones (28, 40 and 52) but small blocks.
Set COMFYUI_PATH to a ComfyUI checkout; these tests are skipped without it.
"""

import os
import sys

import pytest
from test_comfy import (
    PREFIX,
    assert_close,
    header_of,
    load,
    load_file,
    model,
    nodes,
    patcher_for,
    reference,
    save,
    save_file,
    saved_weights,
    state_for,
    torch,
    weights,
)

loader = sys.modules["anima_merge.loader"]
NODE = {
    "20B": nodes.AnimaMergeLayerWise20B(),
    "29B": nodes.AnimaMergeLayerWise29B(),
    "38B": nodes.AnimaMergeLayerWise38B(),
}
CONNECTOR = "net.anima_v2_connector."
BUNDLE = {
    "architecture": "anima_3_8b_semantic_connector_v2_bundle",
    "anima_v2_connector_prefix": CONNECTOR,
    "anima_v2_native_sha256": "0123456789abcdef",
}


def merge(node, first, second, ratio=0.5, mode="slerp", **ratios):
    """``first`` and ``second`` through the loader's value into the merge node of that architecture."""
    groups = NODE[node].ARCH.groups
    return NODE[node].merge(nodes.ModelPair(first, second), mode, **{**dict.fromkeys(groups, ratio), **ratios})[0]


def block_count(patcher):
    names = [key[len(PREFIX) :] for key in weights(patcher)]
    return len({nodes.block_of(name) for name in names} - {None})


def varied(node):
    """A different slider value for every slider of the node."""
    groups = NODE[node].ARCH.groups
    return {group: 0.1 + 0.8 * ((index * 7) % 10) / 10 for index, group in enumerate(groups)}


def expected(node, small, big, merged, ratios, small_first, mode, rounded=False):
    """Check ``merged`` against the weights of the two models, computed with torch in float64."""
    arch = NODE[node].ARCH
    count_small, count_big = block_count(small), block_count(big)
    inverse = {v: k for k, v in nodes.block_map(count_small, count_big).items()}
    node_blocks = nodes.block_map(count_big, arch.blocks)
    small_weights, big_weights = weights(small), weights(big)
    got = weights(merged)
    assert set(got) == set(big_weights)
    for key, value in got.items():
        name = key[len(PREFIX) :]
        index = nodes.block_of(name)
        if index is not None and index not in inverse:  # a block that only the larger model has
            assert torch.equal(value, big_weights[key]), key
            continue
        if index is None:
            other = key
            group = next(g for g in (*nodes.NON_BLOCK_GROUPS, nodes.ADAPTER_GROUP) if name.startswith(g))
        else:
            rest = name.split(".", 2)[2]
            other = f"{PREFIX}blocks.{inverse[index]}.{rest}"
            group = f"blocks.{node_blocks[index]}."
        first, second = (
            (small_weights[other], big_weights[key]) if small_first else (big_weights[key], small_weights[other])
        )
        want = reference(first, second, ratios[group], mode, torch.float32)
        if rounded:  # the reference starts from a weight that was rounded to float32; the node does not
            assert torch.allclose(value.double(), want, rtol=1e-5, atol=1e-7), key
        else:
            assert_close(value, want, torch.float32, f"{key} {mode} {ratios[group]}")


# ---------------------------------------------------------- the same generation


@pytest.mark.parametrize(("node", "blocks"), [("29B", 40), ("38B", 52)])
def test_two_models_of_the_nodes_own_generation(node, blocks):
    first, second = model(blocks=blocks, seed=1), model(blocks=blocks, seed=2)
    ratios = varied(node)
    merged = merge(node, first, second, **ratios)
    expected(node, second, first, merged, ratios, small_first=False, mode="slerp")
    assert block_count(merged) == blocks


# ------------------------------------------------------- different generations


@pytest.mark.parametrize(
    ("node", "small_blocks", "big_blocks"),
    [("29B", 28, 40), ("38B", 28, 52), ("38B", 40, 52), ("38B", 28, 40)],
)
@pytest.mark.parametrize("small_first", [True, False], ids=["small first", "small second"])
@pytest.mark.parametrize("mode", ["slerp", "linear"])
def test_a_smaller_model_is_matched_block_by_block(node, small_blocks, big_blocks, small_first, mode):
    small, big = model(blocks=small_blocks, seed=3), model(blocks=big_blocks, seed=4)
    ratios = varied(node)
    first, second = (small, big) if small_first else (big, small)
    merged = merge(node, first, second, mode=mode, **ratios)
    assert block_count(merged) == big_blocks  # the larger of the two sets the result
    expected(node, small, big, merged, ratios, small_first, mode)


def test_the_result_is_a_copy_of_the_larger_model():
    small, big = model(blocks=28, seed=5), model(blocks=40, seed=6)
    for first, second in ((small, big), (big, small)):
        merged = merge("29B", first, second, 1.0)
        assert merged is not big and merged is not small
        assert block_count(merged) == 40
    # ratio 0.0 with the larger model second leaves its weights untouched, ratio 1.0 takes the 2B ones
    kept = weights(merge("29B", small, big, 0.0))
    assert all(torch.equal(kept[key], value) for key, value in weights(big).items())


def test_sliders_of_blocks_that_a_model_does_not_have_are_ignored():
    small, big = model(blocks=28, seed=7), model(blocks=40, seed=8)
    inserted = [f"blocks.{i}." for i in nodes.inserted_blocks(28, 40)]
    base = merge("29B", small, big, 0.5)
    other = merge("29B", small, big, 0.5, **dict.fromkeys(inserted, 0.0))
    for key, value in weights(base).items():
        assert torch.equal(value, weights(other)[key]), key
    # ... and the slider of a block that both models have is not
    changed = merge("29B", small, big, 0.5, **{"blocks.0.": 0.9})
    assert not all(torch.equal(v, weights(base)[k]) for k, v in weights(changed).items() if ".blocks.0." in k)


def test_generations_the_models_do_not_have_are_ignored_in_the_3_8b_node():
    first, second = model(blocks=40, seed=9), model(blocks=40, seed=10)
    new = [f"blocks.{i}." for i in nodes.inserted_blocks(40, 52)]
    base = merge("38B", first, second, 0.3)
    other = merge("38B", first, second, 0.3, **dict.fromkeys(new, 0.9))
    assert block_count(base) == 40  # two 2.9B models make a 2.9B model
    for key, value in weights(base).items():
        assert torch.equal(value, weights(other)[key]), key


def test_only_the_sliders_that_merged_something_are_recorded():
    small, big = model(blocks=28, seed=11), model(blocks=40, seed=12)
    merged = merge("29B", small, big, 0.5)
    share = merged.get_attachment("anima_merge").origin.share
    inserted = {f"blocks.{i}." for i in nodes.inserted_blocks(28, 40)}
    assert not inserted & set(share)
    assert len(share) == 3 + 28 + 2
    merged = merge("38B", model(blocks=40, seed=13), model(blocks=40, seed=14), 0.5)
    share = merged.get_attachment("anima_merge").origin.share
    assert not {f"blocks.{i}." for i in nodes.inserted_blocks(40, 52)} & set(share)
    assert len(share) == 3 + 40 + 2


def test_merge_results_can_be_merged_again():
    first = merge("29B", model(blocks=28, seed=15), model(blocks=40, seed=16), 0.4)
    third = model(blocks=40, seed=17)
    ratios = varied("29B")
    merged = merge("29B", first, third, **ratios)
    expected("29B", third, first, merged, ratios, small_first=False, mode="slerp", rounded=True)


def test_a_model_of_the_next_generation_is_refused_by_the_smaller_nodes():
    for node, count in (("20B", 40), ("29B", 52)):
        with pytest.raises(ValueError, match=r"cannot be merged[\s\S]*blocks"):
            merge(node, model(blocks=count, seed=1), model(blocks=28, seed=2))


@pytest.mark.parametrize("blocks", [27, 29, 39, 41, 51, 53])
def test_other_block_counts_are_refused(blocks):
    with pytest.raises(ValueError, match="cannot be merged"):
        merge("38B", model(blocks=blocks, seed=1), model(blocks=52, seed=2))


def test_the_merge_node_needs_the_loader_output():
    with pytest.raises(ValueError, match="Loader"):
        NODE["29B"].merge(model(blocks=40), "slerp")


# ---------------------------------------------------------------------- saving


@pytest.mark.parametrize(("node", "small", "big"), [("29B", 28, 40), ("38B", 28, 52)])
def test_a_merge_of_different_generations_is_saved_with_the_larger_layout(output, node, small, big):
    first, second = model(blocks=small, seed=18), model(blocks=big, seed=19)
    ratios = varied(node)
    merged = merge(node, first, second, **ratios)
    path = save(merged, output, "FP32")
    got = saved_weights(path)
    assert set(got) == set(weights(merged))
    for key, value in weights(merged).items():
        assert_close(got[key], value.double(), torch.float32, key)
    assert not any(key.startswith("net.anima_v2_connector.") for key in header_of(path))


# ------------------------------------------------------------ the 3.8B connector


def connector_file(folder, name, blocks, seed, connector=True, metadata=None):
    """A 3.8B v1.1 file: the diffusion model plus the connector under ``net.anima_v2_connector.``."""
    data = {"model.diffusion_model." + k: v.contiguous() for k, v in state_for(blocks=blocks, seed=seed).items()}
    generator = torch.Generator().manual_seed(seed + 1000)
    if connector:
        data[CONNECTOR + "proj.weight"] = torch.randn(16, 16, generator=generator)
        data[CONNECTOR + "norm.bias"] = torch.randn(16, generator=generator)
    path = os.path.join(folder, name)
    save_file(data, path, metadata=BUNDLE if metadata is None else metadata)
    return path


def open_connector_file(path, blocks):
    """Like a loader node: the diffusion weights only, and a patcher that remembers its file."""
    state = {
        k.removeprefix("model.diffusion_model."): v.clone()
        for k, v in load_file(path).items()
        if k.startswith("model.diffusion_model.")
    }
    patcher = patcher_for(state, blocks=blocks)
    patcher.cached_patcher_init = (open_connector_file, (str(path), blocks))
    return patcher


def test_the_connector_is_merged_with_its_own_slider(output, tmp_path):
    one = connector_file(tmp_path, "one.safetensors", 52, 20)
    two = connector_file(tmp_path, "two.safetensors", 52, 21)
    first, second = open_connector_file(one, 52), open_connector_file(two, 52)
    merged = merge("38B", first, second, 1.0, **{"anima_v2_connector.": 0.25})
    path = save(merged, output, "FP32")
    got, a, b = load_file(path), load_file(one), load_file(two)
    for name in ("proj.weight", "norm.bias"):
        want = reference(a[CONNECTOR + name], b[CONNECTOR + name], 0.25, "slerp", torch.float32)
        assert_close(got[CONNECTOR + name], want, torch.float32, name)
    header = header_of(path)
    assert header["__metadata__"]["architecture"] == BUNDLE["architecture"]
    assert header["__metadata__"]["anima_v2_connector_prefix"] == CONNECTOR
    assert header["__metadata__"]["anima_v2_native_sha256"] == BUNDLE["anima_v2_native_sha256"]
    # the diffusion weights were not touched by the connector slider
    assert torch.equal(
        saved_weights(path)[PREFIX + "x_embedder.proj.1.weight"], a["model.diffusion_model.x_embedder.proj.1.weight"]
    )


@pytest.mark.parametrize("has_connector", ["model1", "model2"])
def test_a_connector_that_only_one_model_has_is_copied(output, tmp_path, has_connector):
    with_connector = connector_file(tmp_path, "with.safetensors", 52, 22)
    without = connector_file(tmp_path, "without.safetensors", 52, 23, connector=False, metadata={})
    models = [open_connector_file(with_connector, 52), open_connector_file(without, 52)]
    if has_connector == "model2":
        models.reverse()
    merged = merge("38B", *models, 0.5, **{"anima_v2_connector.": 0.5})
    assert "anima_v2_connector." not in merged.get_attachment("anima_merge").origin.share
    path = save(merged, output, "FP32")
    got, original = load_file(path), load_file(with_connector)
    for name in ("proj.weight", "norm.bias"):
        assert torch.equal(got[CONNECTOR + name], original[CONNECTOR + name])
    assert header_of(path)["__metadata__"]["architecture"] == BUNDLE["architecture"]


def test_a_model_file_with_a_connector_is_saved_with_it(output, tmp_path):
    source = connector_file(tmp_path, "model.safetensors", 52, 24)
    path = save(open_connector_file(source, 52), output, "FP32")
    got, original = load_file(path), load_file(source)
    assert {k for k in got if k.startswith(CONNECTOR)} == {k for k in original if k.startswith(CONNECTOR)}
    for key in original:
        assert torch.equal(got[key], original[key]), key


def test_the_connector_is_not_taken_from_the_file_of_a_node_that_has_none(output, tmp_path):
    one = connector_file(tmp_path, "one.safetensors", 40, 25)
    two = connector_file(tmp_path, "two.safetensors", 40, 26)
    merged = merge("29B", open_connector_file(one, 40), open_connector_file(two, 40), 0.5)
    path = save(merged, output, "FP32")
    assert not any(key.startswith(CONNECTOR) for key in header_of(path))
    assert "architecture" not in header_of(path)["__metadata__"]


def test_the_connector_survives_chained_merges(output, tmp_path):
    one = connector_file(tmp_path, "one.safetensors", 52, 27)
    two = connector_file(tmp_path, "two.safetensors", 52, 28)
    three = connector_file(tmp_path, "three.safetensors", 40, 29, connector=False, metadata={})
    first = merge("38B", open_connector_file(one, 52), open_connector_file(two, 52), 0.5)
    final = merge("38B", first, open_connector_file(three, 40), 0.5)
    path = save(final, output, "FP32")
    got, a, b = load_file(path), load_file(one), load_file(two)
    for name in ("proj.weight", "norm.bias"):
        want = reference(a[CONNECTOR + name], b[CONNECTOR + name], 0.5, "slerp", torch.float32)
        assert_close(got[CONNECTOR + name], want, torch.float32, name)


def test_merging_the_llm_adapter_with_a_connector_is_warned_about(tmp_path, caplog):
    one = connector_file(tmp_path, "one.safetensors", 52, 30)
    two = connector_file(tmp_path, "two.safetensors", 52, 31)
    models = (open_connector_file(one, 52), open_connector_file(two, 52))
    merge("38B", *models, 1.0, **{"llm_adapter.": 1.0})
    assert "quality anchor" not in caplog.text
    merge("38B", *models, 1.0, **{"llm_adapter.": 0.5})
    assert "quality anchor" in caplog.text


# ------------------------------------------------------------------ the loader


def test_loader_definition():
    spec = loader.AnimaMergeLayerWiseLoader.INPUT_TYPES()
    assert list(spec["required"]) == ["model1", "model1_dtype", "model2", "model2_dtype"]
    assert list(spec["optional"]) == ["model1_input", "model2_input"]
    assert spec["optional"]["model1_input"][0] == "MODEL"
    assert loader.AnimaMergeLayerWiseLoader.RETURN_TYPES == (nodes.PAIR,)
    # one input terminal on the merge node, whatever its architecture
    for merge_node in NODE.values():
        inputs = merge_node.INPUT_TYPES()["required"]
        assert [name for name, value in inputs.items() if value[0] == nodes.PAIR] == ["models"]
        assert not any(value[0] == "MODEL" for value in inputs.values())


def test_loader_reads_files_in_their_stored_type_and_prefers_connected_models(tmp_path, monkeypatch):
    path = connector_file(tmp_path, "stored.safetensors", 28, 32, connector=False, metadata={})
    calls = []

    def fake(file, model_options):
        calls.append((os.path.basename(file), model_options))
        return load(file)

    monkeypatch.setattr(loader.folder_paths, "get_full_path", lambda kind, name: os.path.join(str(tmp_path), name))
    monkeypatch.setattr(loader.comfy.sd, "load_diffusion_model", fake)
    assert os.path.exists(path)

    node = loader.AnimaMergeLayerWiseLoader()
    pair = node.load("stored.safetensors", "as_stored", "stored.safetensors", "default")[0]
    assert calls == [("stored.safetensors", {"dtype": torch.float32}), ("stored.safetensors", {})]
    assert isinstance(pair, nodes.ModelPair)

    connected = model(blocks=28, seed=33)
    calls.clear()
    pair = node.load("stored.safetensors", "as_stored", "stored.safetensors", "as_stored", model2_input=connected)[0]
    assert pair.model2 is connected
    assert len(calls) == 1
    with pytest.raises(FileNotFoundError):
        monkeypatch.setattr(loader.folder_paths, "get_full_path", lambda kind, name: None)
        node.load("missing.safetensors", "default", "missing.safetensors", "default")
