"""The block tables of the 2B, 2.9B and 3.8B generations. Needs neither torch nor ComfyUI."""

import importlib.util
import os

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("architectures", os.path.join(ROOT, "architectures.py"))
architectures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(architectures)


def test_the_generations_insert_twelve_blocks_each():
    assert architectures.COUNTS == (28, 40, 52)
    for count, positions in architectures.INSERTED.items():
        assert len(positions) == 12 == len(set(positions))
        assert all(0 <= position < count for position in positions)


@pytest.mark.parametrize(("source", "target"), [(28, 28), (28, 40), (40, 52), (28, 52), (40, 40), (52, 52)])
def test_block_maps_are_increasing_and_complete(source, target):
    mapping = architectures.block_map(source, target)
    assert sorted(mapping) == list(range(source))
    values = [mapping[i] for i in range(source)]
    assert values == sorted(set(values))  # order is kept, no two blocks share a place
    assert all(0 <= value < target for value in values)
    assert len(architectures.inserted_blocks(source, target)) == target - source


def test_the_2b_blocks_in_the_2_9b_model():
    mapping = architectures.block_map(28, 40)
    assert [mapping[i] for i in range(5)] == [0, 1, 3, 4, 6]  # 2 and 5 are new
    assert architectures.inserted_blocks(28, 40) == list(architectures.INSERTED[40])


def test_the_2_9b_blocks_in_the_3_8b_model():
    assert architectures.inserted_blocks(40, 52) == list(architectures.INSERTED[52])
    assert [architectures.block_map(40, 52)[i] for i in range(5)] == [0, 1, 2, 4, 5]  # 3 and 7 are new


def test_the_map_from_2b_to_3_8b_is_the_two_steps_in_a_row():
    first, second = architectures.block_map(28, 40), architectures.block_map(40, 52)
    assert architectures.block_map(28, 52) == {i: second[first[i]] for i in range(28)}
    assert len(architectures.inserted_blocks(28, 52)) == 24


@pytest.mark.parametrize(("source", "target"), [(40, 28), (27, 40), (28, 41), (52, 40)])
def test_impossible_maps_are_refused(source, target):
    with pytest.raises(ValueError, match="no block mapping"):
        architectures.block_map(source, target)


def test_names_are_translated_by_block():
    mapping = architectures.block_map(28, 40)
    assert architectures.translate("blocks.2.mlp.layer1.weight", mapping) == "blocks.3.mlp.layer1.weight"
    assert architectures.translate("final_layer.linear.weight", mapping) == "final_layer.linear.weight"
    # the blocks of the llm_adapter are not diffusion blocks
    assert architectures.translate("llm_adapter.blocks.1.norm.weight", mapping) == "llm_adapter.blocks.1.norm.weight"
    assert architectures.block_of("blocks.27.x") == 27
    assert architectures.block_of("llm_adapter.blocks.1.x") is None


def test_sliders_of_each_node():
    groups = {key: architecture.groups for key, architecture in architectures.ARCHITECTURES.items()}
    assert [len(groups[key]) for key in ("20B", "29B", "38B")] == [33, 45, 58]
    assert groups["20B"][:4] == ["x_embedder.", "t_embedder.", "t_embedding_norm.", "blocks.0."]
    assert groups["29B"][-3:] == ["blocks.39.", "final_layer.", "llm_adapter."]
    assert groups["38B"][-3:] == ["final_layer.", "llm_adapter.", "anima_v2_connector."]
    assert "anima_v2_connector." not in groups["29B"]
    assert architectures.ARCHITECTURES["29B"].accepted == (28, 40)
    assert architectures.ARCHITECTURES["38B"].accepted == (28, 40, 52)
