from __future__ import annotations

from pathlib import Path
from typing import Any, TYPE_CHECKING

from py3dtiles.exceptions import InvalidTilesetError, Py3dtilesException, TilerException
from py3dtiles.typing import ContentType
from .binary_content import read_binary_tile_content, TileContent
from .bounding_volume import BoundingVolume
from .bounding_volume_box import BoundingVolumeBox
from .root_property import RootProperty

if TYPE_CHECKING:
    from typing_extensions import Self
    from .tileset import TileSet


class Content(RootProperty[ContentType]):
    def __init__(
        self,
        content_ref: TileContent | TileSet | None = None,
        uri: Path | None = None,
        bounding_volume: BoundingVolume[Any] | None = None,
        group: int | None = None,
    ) -> None:
        super().__init__()
        self.content_ref = content_ref
        self.uri = uri
        self.bounding_volume = bounding_volume
        self.group = group

    @classmethod
    def from_dict(cls, content_dict: ContentType) -> Self:
        content = cls(uri=Path(content_dict["uri"]))

        content.set_properties_from_dict(content_dict)

        if "boundingVolume" in content_dict:
            if "box" in content_dict["boundingVolume"]:
                content.bounding_volume = BoundingVolumeBox.from_dict(content_dict["boundingVolume"])  # type: ignore [arg-type]
            elif (
                "region" in content_dict["boundingVolume"]
                or "sphere" in content_dict["boundingVolume"]
            ):
                raise NotImplementedError(
                    "The support of bounding volume region and sphere is not implemented yet"
                )
            else:
                raise InvalidTilesetError(
                    f"The bounding volume {list(content_dict['boundingVolume'].keys())[0]} is unknown"
                )

        if "group" in content_dict:
            content.group = int(content_dict["group"])

        return content

    def get_or_fetch_object(self, root_uri: Path | None) -> TileContent | TileSet:
        """
        If a `content_ref` has been set, returns this content.
        If the content ref is None and an uri has been set, the tile will load the file and return its content.

        :param root_uri: the base uri which the content uri is relative to. Usually the directory containing the tileset containing this tile.
        """
        self._load_tile_content(root_uri)
        if self.content_ref is None:
            raise Py3dtilesException(
                "self.tile_content cannot be None here, seems to be a py3dtiles issue."
            )
        return self.content_ref

    def has_content_loaded(self) -> bool:
        """
        Returns if there is a content ref loaded in this content.
        """
        return self.content_ref is not None

    def delete_on_disk(self, root_uri: Path, delete_sub_tileset: bool = False) -> None:
        """
        Deletes the content data on disk. The uri of the folder where tileset is, should be defined.

        :param root_uri: The folder where tileset is
        :param delete_sub_tileset: If True, all tilesets present as tile content will be removed as well as their content.
        If False, the linked tilesets in tiles won't be removed.
        """
        # if there is no content_uri, there is no file to remove
        if self.uri is None:
            return

        if self.uri.is_absolute():
            tile_content_path = self.uri
        else:
            tile_content_path = root_uri / self.uri

        if tile_content_path.suffix == ".json":
            if delete_sub_tileset:
                self.get_or_fetch_object(root_uri).delete_on_disk(tile_content_path)  # type: ignore
        else:
            tile_content_path.unlink()

    def write_content(self, root_uri: Path | None) -> None:
        """
        Write (or overwrite) the *content ref* to the directory specified
        as parameter and withing the relative filename designated by
        the content's uri.

        :param root_uri: the base uri of this tile, usually the folder where the tileset is
        """

        if self.content_ref is None:
            raise TilerException(
                "The content has no content ref. "
                "A ref (TileContent or TileSet) should be added in the content."
            )

        if self.uri is None:
            raise TilerException("content.uri is None, cannot write the content ref")

        if self.uri.is_absolute():
            content_path = self.uri
        else:
            if root_uri is None:
                raise ValueError("No root_uri given and content.uri is not absolute")
            content_path = root_uri / self.uri

        # Make sure the output directory exists (note that target_dir may
        # be a sub-directory of 'directory' because the uri might hold its
        # own path):
        content_path.parent.mkdir(parents=True, exist_ok=True)

        if isinstance(self.content_ref, TileContent):
            self.content_ref.save_as(content_path)
        else:
            self.content_ref.write_to_directory(content_path)

    def to_dict(self) -> ContentType:
        if self.uri is None:
            raise InvalidTilesetError("A Content object must have an uri.")

        dict_data: ContentType = {"uri": str(self.uri)}

        if self.bounding_volume is not None:
            dict_data["boundingVolume"] = self.bounding_volume.to_dict()

        if self.group is not None:
            dict_data["group"] = self.group

        return self.add_root_properties_to_dict(dict_data)

    def _load_tile_content(self, root_uri: Path | None) -> None:
        if self.content_ref:
            return

        if not self.uri:
            raise RuntimeError("Cannot load a content without an uri")

        if self.uri.is_absolute():
            uri = self.uri
        else:
            if root_uri is None:
                raise RuntimeError(
                    "Cannot load a content without a root_uri if self.uri is relative"
                )
            uri = root_uri / self.uri

        if uri.suffix == ".json":
            from .tileset import TileSet

            self.content_ref = TileSet.from_file(uri)
        else:
            self.content_ref = read_binary_tile_content(uri)
