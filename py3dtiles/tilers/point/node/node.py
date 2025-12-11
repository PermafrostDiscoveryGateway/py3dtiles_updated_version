from __future__ import annotations

import copy
import pickle
from collections.abc import Generator, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any, TypedDict, TypeVar

import numpy as np
import numpy.typing as npt

from py3dtiles.points import Points
from py3dtiles.tilers.point.pnts import MIN_POINT_SIZE
from py3dtiles.tileset.tile import Tile
from py3dtiles.tileset.tileset import TileSet
from py3dtiles.typing import ExtraFieldsDescription
from py3dtiles.utils import (
    SubdivisionType,
    aabb_size_to_subdivision_type,
    split_aabb,
)

from .distance import xyz_to_child_index
from .points_grid import Grid

if TYPE_CHECKING:
    from typing_extensions import NotRequired

    from .node_catalog import NodeCatalog

    _T = TypeVar("_T", bound=npt.NBitBase)


class DummyNodeDictType(TypedDict):
    children: NotRequired[list[bytes]]
    grid: NotRequired[Grid]
    points: NotRequired[list[Points]]


class DummyNode:
    def __init__(self, _bytes: DummyNodeDictType) -> None:
        if "children" in _bytes:
            self.children: list[bytes] | None = _bytes["children"]
            self.grid = _bytes["grid"]
        else:
            self.children = None
            self.points = _bytes["points"]

    def get_points(self) -> Points | None:
        if self.children:
            return self.grid.get_points()
        else:
            points = self.points
            if len(points) == 0:
                return None
            xyz = np.concatenate(tuple([pt.positions for pt in points]))

            if points[0].colors is None:
                # assume we don't have color
                rgb: npt.NDArray[np.uint8] | None = None
            else:
                # is not none only to make mypy happy
                rgb = np.concatenate(
                    tuple([pt.colors for pt in points if pt.colors is not None])
                )

            extra_fields = {}
            for f in self.points[0].extra_fields.keys():
                extra_fields[f] = np.concatenate(
                    tuple([pt.extra_fields[f] for pt in points])
                )

            return Points(positions=xyz, colors=rgb, extra_fields=extra_fields)


class Node:
    """docstring for Node"""

    __slots__ = (
        "name",
        "aabb",
        "aabb_size",
        "inv_aabb_size",
        "aabb_center",
        "spacing",
        "include_rgb",
        "extra_fields",
        "pending_points",
        "children",
        "grid",
        "points",
        "dirty",
    )

    def __init__(
        self,
        name: bytes,
        aabb: npt.NDArray[np.float64 | np.float64],
        spacing: float,
        include_rgb: bool,
        extra_fields: list[ExtraFieldsDescription],
    ) -> None:
        super().__init__()
        self.name = name
        self.aabb = aabb.astype(
            np.float64
        )  # TODO remove astype once the whole typing is done (and once data type issues on numpy arrays are fixed).
        self.aabb_size = np.maximum(self.aabb[1] - self.aabb[0], MIN_POINT_SIZE)
        self.inv_aabb_size = 1.0 / self.aabb_size
        self.aabb_center = (self.aabb[0] + self.aabb[1]) * 0.5
        self.spacing = spacing
        self.include_rgb = include_rgb
        self.extra_fields = extra_fields
        self.pending_points: list[Points] = []
        self.children: list[bytes] | None = None
        self.grid = Grid(self.spacing, self.include_rgb, self.extra_fields)
        self.points: list[Points] = []
        self.dirty = False

    @staticmethod
    def create_child_node_from_parent(
        name: bytes,
        parent_aabb: npt.NDArray[np.floating[_T]],
        parent_spacing: float,
        include_rgb: bool,
        extra_fields: list[ExtraFieldsDescription],
    ) -> Node:
        spacing = parent_spacing * 0.5
        aabb = split_aabb(parent_aabb, int(name[-1])) if len(name) > 0 else parent_aabb
        # let's build a new Node
        return Node(name, aabb.astype(np.float64), spacing, include_rgb, extra_fields)

    def save_to_bytes(self) -> bytes:
        sub_pickle: dict[str, Any] = {}
        if self.children is not None:
            sub_pickle["children"] = self.children
            sub_pickle["grid"] = self.grid
        else:
            sub_pickle["points"] = self.points

        return pickle.dumps(sub_pickle)

    def load_from_bytes(self, byt: bytes) -> None:
        sub_pickle = pickle.loads(byt)
        if "children" in sub_pickle:
            self.children = sub_pickle["children"]
            self.grid = sub_pickle["grid"]
        else:
            self.points = sub_pickle["points"]

    def insert(
        self,
        scale: float,
        points: Points,
        *,
        make_empty_node: bool = False,
        max_tile_size: int = 20_000,
    ) -> None:
        if make_empty_node:
            self.children = []
            self.pending_points.append(points)
            return

        # fastpath
        if self.children is None:
            self.points.append(points)
            count = sum([pt.positions.shape[0] for pt in self.points])
            # stop subdividing if spacing is 1mm
            if count >= max_tile_size and self.spacing > 0.001 * scale:
                self._split(scale, max_tile_size)
            self.dirty = True

            return

        # Spécifique shom: on ne veut pas de points dans les noeuds
        # intermédiaires car on utilise py3dtiles uniquement pour ses capacités
        # de tuilage. Dès qu'on a des enfants, on veut donc les "pousser" dans
        # les noeuds enfants.
        # Note: juste au dessus, on met des points dans self.points, mais
        # lorsqu'on créé les enfants (appel de self._split juste au dessus), on
        # prend tout ces points et on les réinsère. On repasse donc dans  cette
        # méthode et on arrive dans cette branche.'
        self.pending_points.append(points)
        grid_points = self.grid.get_points()
        if grid_points is not None:
            self.pending_points.append(grid_points)
        self.dirty = True
        return

    def needs_balance(self) -> bool:
        if self.children is not None:
            return self.grid.needs_balance()
        return False

    def flush_pending_points(
        self, catalog: NodeCatalog, scale: float, max_tile_size: int
    ) -> None:
        for name, pt in self._get_pending_points():
            catalog.get_node(name).insert(scale, pt, max_tile_size=max_tile_size)
        self.pending_points = []

    def dump_pending_points(self) -> list[tuple[bytes, bytes, int]]:
        result = []
        for name, pt in self._get_pending_points():
            points_dict = {
                "xyz": pt.positions,
                "rgb": pt.colors,
                "extra_fields": pt.extra_fields,
            }
            result.append((name, pickle.dumps(points_dict), len(pt.positions)))

        self.pending_points = []
        return result

    def get_pending_points_count(self) -> int:
        return sum([pt.positions.shape[0] for pt in self.pending_points])

    def _get_pending_points(
        self,
    ) -> Iterator[tuple[bytes, Points]]:
        if not self.pending_points:
            return

        pending_xyz_arr = np.concatenate([pt.positions for pt in self.pending_points])
        if self.include_rgb:
            pending_rgb_arr = np.concatenate([pt.colors for pt in self.pending_points])
        pending_extra_fields: dict[str, npt.NDArray[Any]] = {}
        for pt in self.pending_points:
            for field, arr in pt.extra_fields.items():
                if pending_extra_fields.get(field) is None:
                    pending_extra_fields[field] = arr
                else:
                    pending_extra_fields[field] = np.append(
                        pending_extra_fields[field], arr, axis=0
                    )
        t = aabb_size_to_subdivision_type(self.aabb_size)
        if t == SubdivisionType.QUADTREE:
            indices = xyz_to_child_index(
                pending_xyz_arr,
                np.array(
                    [self.aabb_center[0], self.aabb_center[1], self.aabb[1][2]],
                    dtype=np.float64,
                ),
            )
        else:
            indices = xyz_to_child_index(pending_xyz_arr, self.aabb_center)

        # unique children list
        childs = np.unique(indices)

        # make sure all children nodes exist
        for child in childs:
            name = "{}{}".format(self.name.decode("ascii"), child).encode("ascii")
            # create missing nodes, only for remembering they exist.
            # We don't want to serialize them
            # probably not needed...
            if self.children is not None and name not in self.children:
                self.children += [name]
                self.dirty = True
                # print('Added node {}'.format(name))

            mask = indices - child == 0
            xyz = pending_xyz_arr[mask]
            if len(xyz) > 0:
                extra_fields = {}
                for f, arr in pending_extra_fields.items():
                    extra_fields[f] = arr[mask]
                yield name, Points(
                    positions=xyz,
                    colors=pending_rgb_arr[mask] if self.include_rgb else None,
                    extra_fields=extra_fields,
                )

    def _split(self, scale: float, max_tile_size: int) -> None:
        self.children = []
        for pt in self.points:
            self.insert(scale, pt, max_tile_size=max_tile_size)
        self.points = []

    def get_point_count(
        self, node_catalog: NodeCatalog, max_depth: int, depth: int = 0
    ) -> int:
        if self.children is None:
            return sum([pt.positions.shape[0] for pt in self.points])
        else:
            count = self.grid.get_point_count()
            if depth < max_depth:
                for n in self.children:
                    count += node_catalog.get_node(n).get_point_count(
                        node_catalog, max_depth, depth + 1
                    )
            return count

    def get_points(self) -> Points | None:
        if self.children is None:
            if len(self.points) == 0:
                return None
            xyz = np.concatenate(tuple([pt.positions for pt in self.points]))

            if self.points[0].colors is not None:
                # the "or []" is just to make mypy happy. Normally it shouldn't be None here
                rgb: npt.NDArray[np.uint8 | np.uint16] | None = np.concatenate(
                    tuple([pt.colors or [] for pt in self.points])
                )
            else:
                rgb = None

            extra_fields = {}
            for f in self.extra_fields:
                extra_fields[f.name] = np.concatenate(
                    tuple([pt.extra_fields[f.name] for pt in self.points])
                )

            return Points(positions=xyz, colors=rgb, extra_fields=extra_fields)
        else:
            return self.grid.get_points()

    def get_child_names(self) -> Generator[bytes]:
        for number_child in range(8):
            yield f"{self.name.decode('ascii')}{number_child}".encode("ascii")


def split_tileset(tile: Tile, split_name: str, folder: Path) -> Tile:
    tile.set_refine_mode("ADD")
    tileset = TileSet(geometric_error=tile.geometric_error)
    tileset.root_tile = copy.deepcopy(tile)
    tileset_name = Path(f"tileset.{split_name}.json")
    tileset.write_as_json(folder / tileset_name)
    tile.content_uri = tileset_name
    tile.children = []

    return tile
