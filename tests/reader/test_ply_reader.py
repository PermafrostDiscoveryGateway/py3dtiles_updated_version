"""Test the point cloud readers.

The example that is run in the test (`simple.ply`) comes from the [CGAL repository](https://github.com/CGAL/cgal/blob/master/Data/data/points_3/b9_training.ply). Thanks to their maintainers (for more details, please refer to CGAL, Computational Geometry Algorithms Library, https://www.cgal.org):

"""

from pathlib import Path
from typing import Any, Dict, Generator

import numpy as np
import plyfile
from pytest import fixture, raises

from py3dtiles.reader.ply_reader import PlyReader, create_plydata_with_renamed_property
from py3dtiles.geom import Vec3, Aabb

DATA_DIRECTORY = Path(__file__).parent.parent / "fixtures"


@fixture
def ply_filepath() -> Generator[Path, None, None]:
    yield DATA_DIRECTORY / "simple.ply"


@fixture
def buggy_ply_filepath() -> Generator[Path, None, None]:
    yield DATA_DIRECTORY / "buggy.ply"


@fixture(params=["wrongname", "vertex"])
def buggy_ply_data(request) -> Generator[Dict[str, Any], None, None]:  # type: ignore [no-untyped-def]
    """This ply data does not contain any 'vertex' element!"""
    types = [("x", np.float32, (5,)), ("y", np.float32, (5,)), ("z", np.float32, (5,))]
    data = [(np.random.sample(5), np.random.sample(5), np.random.sample(5))]
    if request.param == "wrongname":
        arr = np.array(data, dtype=np.dtype(types))
    else:
        arr = np.array([data[0][:2]], np.dtype(types[:2]))
    ply_item = plyfile.PlyElement.describe(data=arr, name=request.param)
    ply_data = plyfile.PlyData(elements=[ply_item])
    yield {
        "data": ply_data,
        "msg": "vertex" if request.param == "wrongname" else "x, y, z",
    }


def test_ply_get_metadata(ply_filepath: Path) -> None:
    ply_metadata = PlyReader.get_metadata(path=ply_filepath)
    expected_point_count = 22300
    expected_aabb = Aabb(min=Vec3.from_array(np.array([5.966480625e05, 2.43620015625e05, 7.350153350830078e01])),
                         max=Vec3.from_array(np.array([5.967389375e05, 2.43731984375e05, 9.718580627441406e01])))
    assert len(ply_metadata.portions) == 1
    mt = ply_metadata.portions[0]
    assert mt.filename == ply_filepath
    assert mt.portion.start == 0
    assert mt.portion.stop == expected_point_count
    assert ply_metadata.aabb.min == expected_aabb.min
    assert ply_metadata.aabb.max == expected_aabb.max
    assert ply_metadata.crs_in is None
    assert ply_metadata.point_count == expected_point_count


def test_ply_get_metadata_buggy(
    buggy_ply_data: Dict[str, Any], buggy_ply_filepath: Path
) -> None:
    buggy_ply_data["data"].write(buggy_ply_filepath)
    with raises(KeyError, match=buggy_ply_data["msg"]):
        _ = PlyReader.get_metadata(path=buggy_ply_filepath)
    buggy_ply_filepath.unlink()


def test_create_plydata_with_renamed_property(ply_filepath: Path) -> None:
    ply_data = plyfile.PlyData.read(ply_filepath)
    modified_ply_data = create_plydata_with_renamed_property(
        ply_data, "label", "classification"
    )
    for prop1, prop2 in zip(
        ply_data["vertex"].properties, modified_ply_data["vertex"].properties
    ):
        assert prop1.name == prop2.name or (
            prop1.name == "label" and prop2.name == "classification"
        )
    for dtype1, dtype2 in zip(
        ply_data["vertex"].data.dtype.names,
        modified_ply_data["vertex"].data.dtype.names,
    ):
        assert dtype1 == dtype2 or (dtype1 == "label" and dtype2 == "classification")
