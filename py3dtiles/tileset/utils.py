import json
from pathlib import Path
from typing import Any

from py3dtiles.exceptions import InvalidTilesetError
from py3dtiles.typing import BoundingVolumeDictType
from .binary_content import read_binary_tile_content
from .bounding_volume import BoundingVolume
from .bounding_volume_box import BoundingVolumeBox


def number_of_points_in_tileset(tileset_path: Path) -> int:
    with tileset_path.open() as f:
        tileset = json.load(f)

    nb_points = 0

    children_tileset_info = [(tileset["root"], tileset["root"]["refine"])]
    while children_tileset_info:
        child_tileset, parent_refine = children_tileset_info.pop()
        child_refine = (
            child_tileset["refine"] if child_tileset.get("refine") else parent_refine
        )

        if "content" in child_tileset:
            content = tileset_path.parent / child_tileset["content"]["uri"]

            pnts_should_count = "children" not in child_tileset or child_refine == "ADD"
            if content.suffix == ".pnts" and pnts_should_count:
                tile = read_binary_tile_content(content)
                nb_points += tile.body.feature_table.nb_points()
            elif content.suffix == ".json":
                with content.open() as f:
                    sub_tileset = json.load(f)
                children_tileset_info.append((sub_tileset["root"], child_refine))

        if "children" in child_tileset:
            children_tileset_info += [
                (sub_child_tileset, child_refine)
                for sub_child_tileset in child_tileset["children"]
            ]

    return nb_points


def get_bounding_volume_from_dict(
    data_dict: BoundingVolumeDictType,
) -> BoundingVolume[Any]:
    if "box" in data_dict:
        return BoundingVolumeBox.from_dict(data_dict)  # type: ignore [arg-type]
    elif "region" in data_dict or "sphere" in data_dict:
        raise NotImplementedError(
            "The support of bounding volume region and sphere is not implemented yet"
        )
    else:
        raise InvalidTilesetError(
            f"The bounding volume {list(data_dict.keys())[0]} is unknown"
        )
