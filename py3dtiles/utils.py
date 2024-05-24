from __future__ import annotations
import dataclasses

from enum import Enum
from io import StringIO
from pathlib import Path, PurePath
from typing import TYPE_CHECKING, Callable, TypeVar

import numpy as np
import numpy.typing as npt
from pyproj import CRS

from py3dtiles.reader.base_reader import Reader
from py3dtiles.reader.xyz_reader import XYZReader
from py3dtiles.geom import Aabb, Vec3

if TYPE_CHECKING:
    from typing_extensions import ParamSpec

    from py3dtiles.tilers.point.node import Node

_T = TypeVar("_T", bound=npt.NBitBase)



def str_to_CRS(srs: str | CRS | None) -> CRS | None:
    """
    Convert a string in a pyproj CRS object. The string could be an epsg code or a Proj4 string. If srs is already
    a CRS object, the function returns the same CRS definition.
    """
    if srs is None:
        return None

    try:
        return CRS.from_epsg(int(srs))  # type: ignore [arg-type]
    except ValueError:
        return CRS(srs)


READER_MAP: dict[str, type[Reader]] = {
    ".xyz": XYZReader,
    ".csv": XYZReader,
}

try:
    from py3dtiles.reader.las_reader import LasReader

    READER_MAP[".las"] = LasReader
    # then check for the presence of laz support
    from importlib.util import find_spec

    if find_spec("laszip") or find_spec("lazrs"):
        READER_MAP[".laz"] = LasReader
except ImportError:
    pass

try:
    from py3dtiles.reader.ply_reader import PlyReader

    READER_MAP[".ply"] = PlyReader
except ImportError:
    pass


if TYPE_CHECKING:
    Param = ParamSpec("Param")
    RetType = TypeVar("RetType")


def profile(func: Callable[Param, RetType]) -> Callable[Param, RetType]:
    from line_profiler import LineProfiler

    def wrapper(*args, **kwargs):  # type: ignore [no-untyped-def]
        lp = LineProfiler()
        deco = lp(func)
        res = deco(*args, **kwargs)
        s = StringIO()
        lp.print_stats(stream=s)
        print(s.getvalue())
        return res

    return wrapper


class SubdivisionType(Enum):
    OCTREE = 1
    QUADTREE = 2


def node_name_to_path(
    working_dir: Path, name: bytes, suffix: str = "", split_len: int = 8
) -> Path:
    """
    Get the path of a tile from its name and the working directory.
    If the name is '222262175' with the suffix '.pnts', the result is 'working_dir/22226217/r5.pnts'
    """
    str_name = name.decode("ascii")
    if len(str_name) <= split_len:
        filename = PurePath("r" + str_name + suffix)
    else:
        # the name is split on every 'split_len' char to avoid to have too many tiles on the same folder.
        sub_folders = [
            str_name[i : i + split_len] for i in range(0, len(str_name), split_len)
        ]
        working_dir = working_dir.joinpath(*sub_folders[:-1])
        filename = PurePath("r" + sub_folders[-1] + suffix)

    full_path = working_dir / filename
    working_dir.mkdir(parents=True, exist_ok=True)

    return full_path


def aabb_size_to_subdivision_type(
    size: Vec3,
) -> SubdivisionType:
    if size.z / min(size.x, size.y) < 0.5:
        return SubdivisionType.QUADTREE
    else:
        return SubdivisionType.OCTREE


def split_aabb(
    aabb: Aabb, index: int, force_quadtree: bool = False
) -> Aabb:
    half = aabb.get_size().multiply_scalar(0.5)
    t = aabb_size_to_subdivision_type(half)

    new_aabb = dataclasses.replace(aabb)
    new_aabb.max.add(half)
    if index & 4:
        new_aabb.min.x += half.x
        new_aabb.max.x += half.x
    if index & 2:
        new_aabb.min.y += half.y
        new_aabb.max.y += half.y

    if force_quadtree or t == SubdivisionType.QUADTREE:
        new_aabb.max.z += half.z
    elif index & 1:
        new_aabb.min.z += half.z
        new_aabb.max.z += half.z

    return new_aabb


def make_aabb_cubic(aabb: Aabb) -> Aabb:
    size = aabb.get_size()
    s = max(size.x, size.y, size.z)
    aabb.max = dataclasses.replace(aabb.min)
    aabb.max.add_scalar(s)
    return aabb


def node_from_name(
    name: bytes,
    parent_aabb: Aabb,
    parent_spacing: float,
) -> Node:
    from py3dtiles.tilers.point.node import Node

    spacing = parent_spacing * 0.5
    aabb = split_aabb(parent_aabb, int(name[-1])) if len(name) > 0 else parent_aabb
    # let's build a new Node
    return Node(name, aabb, spacing)
