from pathlib import Path
import shutil
from typing import Generator

from numpy.testing import assert_array_almost_equal, assert_array_equal
from pyproj import CRS
import pytest

from py3dtiles.convert import convert
from py3dtiles.merger import merge, merge_from_files, merge_with_pnts_content
from py3dtiles.tileset import BoundingVolumeBox, TileSet
from py3dtiles.tileset.binary_content import Pnts, read_binary_tile_content

DATA_DIRECTORY = Path(__file__).parent / "fixtures"

TMP_TILESET_FOLDER = Path("tmp/")


@pytest.fixture(scope="module")
def tileset_path_1() -> Generator[Path, None, None]:
    tileset_folder = TMP_TILESET_FOLDER / "1"
    tileset_folder.parent.mkdir(exist_ok=True)

    convert(
        DATA_DIRECTORY / "with_srs_3857.las",
        crs_out=CRS.from_epsg(3950),
        outfolder=tileset_folder,
    )
    yield tileset_folder / "tileset.json"
    shutil.rmtree(TMP_TILESET_FOLDER, ignore_errors=True)


@pytest.fixture
def tileset_1(tileset_path_1: Path) -> TileSet:
    tileset = TileSet.from_file(tileset_path_1)
    assert tileset.root.content is not None
    tileset.root.content.get_or_fetch_object(tileset_path_1.parent)

    return tileset


@pytest.fixture(scope="module")
def tileset_path_2() -> Generator[Path, None, None]:
    tileset_folder = TMP_TILESET_FOLDER / "2"
    tileset_folder.parent.mkdir(exist_ok=True)

    convert(DATA_DIRECTORY / "with_srs_3950.las", outfolder=tileset_folder)

    yield tileset_folder / "tileset.json"
    shutil.rmtree(TMP_TILESET_FOLDER, ignore_errors=True)


@pytest.fixture
def tileset_2(tileset_path_2: Path) -> TileSet:
    tileset = TileSet.from_file(tileset_path_2)
    assert tileset.root.content is not None
    tileset.root.content.get_or_fetch_object(tileset_path_2.parent)

    return tileset


def test_merge_with_memory_tilesets(tileset_1: TileSet, tileset_2: TileSet) -> None:
    merged_tileset = merge([tileset_1, tileset_2])

    assert len(merged_tileset.root.get_all_children()) == 2

    # The main tilesets should link the tilesets
    assert merged_tileset.root.children[0].content is not None
    assert merged_tileset.root.children[0].content.content_ref is tileset_1
    assert merged_tileset.root.children[1].content is not None
    assert merged_tileset.root.children[1].content.content_ref is tileset_2

    # check if there is no URI
    for tile_child in merged_tileset.root.get_all_children():
        assert tile_child.content is not None
        assert tile_child.content.uri is None

    assert merged_tileset.geometric_error == max(
        tileset_1.root.geometric_error, tileset_2.root.geometric_error
    )
    assert merged_tileset.root.geometric_error == max(
        tileset_1.root.geometric_error, tileset_2.root.geometric_error
    )

    # check if the bounding boxes are consistent
    for tile_child in merged_tileset.root.get_all_children():
        assert tile_child.content is not None
        sub_tileset = tile_child.content.get_or_fetch_object(TMP_TILESET_FOLDER)
        assert isinstance(sub_tileset, TileSet)

        sub_root_bounding_box = sub_tileset.root.bounding_volume
        assert isinstance(sub_root_bounding_box, BoundingVolumeBox)
        sub_root_bounding_box.transform(sub_tileset.root.transform)

        child_bounding_box = tile_child.bounding_volume
        assert isinstance(child_bounding_box, BoundingVolumeBox)
        child_bounding_box.transform(
            merged_tileset.root.transform @ tile_child.transform
        )

        assert_array_almost_equal(sub_root_bounding_box._box, child_bounding_box._box)  # type: ignore [arg-type]

    assert merged_tileset.root.content is None


def test_merge_with_pnts_content_with_memory_tilesets(
    tileset_1: TileSet, tileset_2: TileSet
) -> None:
    merged_tileset = merge_with_pnts_content([tileset_1, tileset_2])

    assert len(merged_tileset.root.get_all_children()) == 2

    # The main tilesets should link the tilesets
    assert merged_tileset.root.children[0].content is not None
    assert merged_tileset.root.children[0].content.content_ref is tileset_1
    assert merged_tileset.root.children[1].content is not None
    assert merged_tileset.root.children[1].content.content_ref is tileset_2

    # check if there is no URI
    for tile_child in merged_tileset.root.get_all_children():
        assert tile_child.content is not None
        assert tile_child.content.uri is None

    assert merged_tileset.geometric_error == 1720.2413811239976
    assert merged_tileset.root.geometric_error == 137.61986044319053

    # check if the bounding boxes are consistent
    for tile_child in merged_tileset.root.get_all_children():
        assert tile_child.content is not None
        sub_tileset = tile_child.content.get_or_fetch_object(TMP_TILESET_FOLDER)
        assert isinstance(sub_tileset, TileSet)

        sub_root_bounding_box = sub_tileset.root.bounding_volume
        assert isinstance(sub_root_bounding_box, BoundingVolumeBox)
        sub_root_bounding_box.transform(sub_tileset.root.transform)

        child_bounding_box = tile_child.bounding_volume
        assert isinstance(child_bounding_box, BoundingVolumeBox)
        child_bounding_box.transform(
            merged_tileset.root.transform @ tile_child.transform
        )

        assert_array_almost_equal(sub_root_bounding_box._box, child_bounding_box._box)  # type: ignore [arg-type]

    assert merged_tileset.root is not None
    assert merged_tileset.root.content is not None

    assert merged_tileset.root.content.uri == Path("r.pnts")

    merged_pnts = merged_tileset.root.content.content_ref
    assert isinstance(merged_pnts, Pnts)
    assert merged_pnts.body.feature_table.nb_points() == 790


def test_merge_with_file_tilesets(tileset_path_1: Path, tileset_path_2: Path) -> None:
    tileset_1 = TileSet.from_file(tileset_path_1)
    tileset_2 = TileSet.from_file(tileset_path_2)

    merged_tileset_path = TMP_TILESET_FOLDER / "merged_tileset.json"

    merge_from_files(
        [tileset_path_1, tileset_path_2],
        merged_tileset_path,
        overwrite=False,
        force_universal_merger=True,
    )

    # The main tilesets should not be modified (for the moment)
    assert tileset_1.to_dict() == TileSet.from_file(tileset_path_1).to_dict()
    assert tileset_2.to_dict() == TileSet.from_file(tileset_path_2).to_dict()

    merged_tileset = TileSet.from_file(merged_tileset_path)

    assert len(merged_tileset.root.get_all_children()) == 2

    # check if URIs are present
    for result, expected in zip(
        merged_tileset.root.get_all_children(), (tileset_path_1, tileset_path_2)
    ):
        assert result.content is not None
        assert result.content.uri == expected.relative_to(merged_tileset_path.parent)

    assert merged_tileset.geometric_error == max(
        tileset_1.root.geometric_error, tileset_2.root.geometric_error
    )
    assert merged_tileset.root.geometric_error == max(
        tileset_1.root.geometric_error, tileset_2.root.geometric_error
    )

    # check if the bounding boxes are consistent
    for tile_child in merged_tileset.root.get_all_children():
        assert tile_child.content is not None
        sub_tileset = tile_child.content.get_or_fetch_object(TMP_TILESET_FOLDER)
        assert isinstance(sub_tileset, TileSet)

        sub_root_bounding_box = sub_tileset.root.bounding_volume
        assert isinstance(sub_root_bounding_box, BoundingVolumeBox)
        sub_root_bounding_box.transform(sub_tileset.root.transform)

        child_bounding_box = tile_child.bounding_volume
        assert isinstance(child_bounding_box, BoundingVolumeBox)
        child_bounding_box.transform(
            merged_tileset.root.transform @ tile_child.transform
        )

        assert_array_equal(sub_root_bounding_box._box, child_bounding_box._box)  # type: ignore [arg-type]

    assert merged_tileset.root.content is None

    merged_tileset_path.unlink()


def test_merge_with_pnts_content_with_file_tilesets(
    tileset_path_1: Path, tileset_path_2: Path
) -> None:
    tileset_1 = TileSet.from_file(tileset_path_1)
    tileset_2 = TileSet.from_file(tileset_path_2)

    merged_tileset_path = TMP_TILESET_FOLDER / "merged_tileset.json"

    merge_from_files(
        [tileset_path_1, tileset_path_2],
        merged_tileset_path,
        overwrite=False,
    )

    # The main tilesets should not be modified (for the moment)
    assert tileset_1.to_dict() == TileSet.from_file(tileset_path_1).to_dict()
    assert tileset_2.to_dict() == TileSet.from_file(tileset_path_2).to_dict()

    merged_tileset = TileSet.from_file(merged_tileset_path)

    assert len(merged_tileset.root.get_all_children()) == 2

    # check if URIs are present
    for result, expected in zip(
        merged_tileset.root.get_all_children(), (tileset_path_1, tileset_path_2)
    ):
        assert result.content is not None
        assert result.content.uri == expected.relative_to(merged_tileset_path.parent)

    assert merged_tileset.geometric_error == 1720.2413811239976
    assert merged_tileset.root.geometric_error == 137.61986044319053

    # check if the bounding boxes are consistent
    for tile_child in merged_tileset.root.get_all_children():
        assert tile_child.content is not None
        sub_tileset = tile_child.content.get_or_fetch_object(TMP_TILESET_FOLDER)
        assert isinstance(sub_tileset, TileSet)

        sub_root_bounding_box = sub_tileset.root.bounding_volume
        assert isinstance(sub_root_bounding_box, BoundingVolumeBox)
        sub_root_bounding_box.transform(sub_tileset.root.transform)

        child_bounding_box = tile_child.bounding_volume
        assert isinstance(child_bounding_box, BoundingVolumeBox)
        child_bounding_box.transform(
            merged_tileset.root.transform @ tile_child.transform
        )

        assert_array_almost_equal(sub_root_bounding_box._box, child_bounding_box._box)  # type: ignore [arg-type]

    merged_pnts_path = merged_tileset_path.parent / "r.pnts"
    assert merged_pnts_path.exists()

    merged_pnts = read_binary_tile_content(merged_pnts_path)
    assert isinstance(merged_pnts, Pnts)

    assert merged_pnts.body.feature_table.nb_points() == 790
