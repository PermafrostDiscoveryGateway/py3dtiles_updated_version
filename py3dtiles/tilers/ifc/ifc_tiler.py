import pickle
import struct
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Generator, List, Optional, Tuple, Union, cast

import ifcopenshell
import ifcopenshell.geom
import lz4.frame as gzip
import numpy as np
import numpy.typing as npt
import zmq
from ifcopenshell.sql import json

from py3dtiles.exceptions import Py3dtilesException
from py3dtiles.tilers.base_tiler import SharedMetadata, Tiler, TilerWorker
from py3dtiles.tilers.point.node.shared_node_store import SharedNodeStore
from py3dtiles.tileset import Tile
from py3dtiles.tileset.bounding_volume_box import BoundingVolumeBox
from py3dtiles.tileset.content.b3dm import B3dm
from py3dtiles.tileset.tileset import TileSet

# NOTE just for typing
if TYPE_CHECKING:
    from ifcopenshell import entity_instance


class IfcNoProjectException(Py3dtilesException):
    """
    Thrown when there is no project in this IfcFile
    """


class IfcSeveralProjectsException(Py3dtilesException):
    """
    Thrown when there is several IfcProjects in the same ifc file (should be forbidden)
    """


class IfcTilerMessage(Enum):
    READ_FILE = b"read_file"
    WRITE_TILE = b"write_tile"


class IfcWorkerMessage(Enum):
    TILE_PARSED = b"tile_parsed"  # sent when anybody wants something to get processed
    TILE_READY = b"tile_ready"  # sent when a b3dm has been written to disk and a tile has been created
    FILE_READ = b"file_read"  # sent when a file has been fully read


@dataclass(frozen=True)
class IfcSharedMetadata(SharedMetadata):
    out_folder: Path


@dataclass
class Material:
    diffuse: float
    specular: float
    specularity: float
    transparency: float


@dataclass
class Geometry:
    verts: list
    faces: list

    def get_size(self):
        print("TODO get_size")

        for v in self.verts:
            # TODO
            print(v)

    def compute_bounding_volume_box(self):
        """
        compute the bbox of this
        """
        # for vert in self.verts:

    def compute_bounding_volume_sphere(self):
        """
        compute the bounding volume sphere
        """


# TODO do we already have that?
class Box:
    minx: float
    maxx: float
    miny: float
    maxy: float


@dataclass
class Mesh:
    geom: Geometry
    materials: List[Material]


@dataclass
class Feature:
    mesh: Union[Mesh, None]
    properties: dict


@dataclass
class IfcTile:
    id: int
    parent_id: Union[int, None]
    members: List[Feature]


# TODO check if this couldn't be replaced by Tile
@dataclass
class IfcTileInfo:
    """
    Lightweight ifc tile info, to be able to reconstruct the tileset
    """

    id: int
    parent_id: Optional[int]
    box: Optional[BoundingVolumeBox]
    has_content: bool
    # TODO later
    # - bounding box
    # - size of smallest elem to calculate bounding_box


# from https://github.com/IfcOpenShell/IfcOpenShell/blob/master/src/ifcblender/io_import_scene_ifc/__init__.py#L72C1-L89C1
def _get_parent(element):
    """This is based on ifcopenshell.app.geom"""
    if element.is_a("IfcOpeningElement"):
        # We skip opening elements as they are nameless.
        # We use this function to get usable collections.
        return _get_parent(element.VoidsElements[0].RelatingBuildingElement)
    if element.is_a("IfcElement"):
        fills = element.FillsVoids
        if len(fills):
            return fills[0].RelatingOpeningElement
        containments = element.ContainedInStructure
        if len(containments):
            return containments[0].RelatingStructure
    if element.is_a("IfcObjectDefinition"):
        decompositions = element.Decomposes
        if len(decompositions):
            return decompositions[0].RelatingObject


# from https://gist.github.com/stefkeB/86b6393a8d248579ac3a0fad8676d96e
def _get_children(element) -> List:
    children = []
    # follow Spatial relation
    if element.is_a("IfcSpatialStructureElement"):
        for rel in element.ContainsElements:
            children.extend(list(rel.RelatedElements))

    # follow Aggregation Relation
    if element.is_a("IfcObjectDefinition"):
        for rel in element.IsDecomposedBy:
            children.extend(list(rel.RelatedObjects))
    return children


TILE_STOPS = [
    "IfcSite",
    "IfcBuilding",
    "ifcbuildingStorey" "IfcSpace",
]


class IfcTilerWorker(TilerWorker[IfcSharedMetadata]):
    ifc_settings: ifcopenshell.geom.settings

    def __init__(self, shared_metadata: IfcSharedMetadata):
        super().__init__(shared_metadata)
        self.ifc_settings = ifcopenshell.geom.settings()
        self.ifc_settings.set(ifcopenshell.geom.settings.INCLUDE_CURVES, True)
        self.ifc_settings.set(ifcopenshell.geom.settings.SEW_SHELLS, True)
        self.ifc_settings.set(ifcopenshell.geom.settings.APPLY_DEFAULT_MATERIALS, False)

    def execute(
        self, skt: zmq.Socket[bytes], command: bytes, content: List[bytes]
    ) -> None:
        if command == IfcTilerMessage.READ_FILE.value:
            self.execute_read_file(skt, content)
        elif command == IfcTilerMessage.WRITE_TILE.value:
            self.write_tile(skt, content)
        else:
            raise NotImplementedError(f"Unkown command {command!r}")

    def execute_read_file(self, skt: zmq.Socket[bytes], content: List[bytes]) -> None:
        current_tile_id = 0
        parameters = pickle.loads(content[0])
        model = ifcopenshell.open(parameters["filename"])
        projects = model.by_type("IfcProject")
        if len(projects) == 0:
            # TODO default message
            raise IfcNoProjectException()

        if len(projects) > 1:
            # TODO message
            raise IfcSeveralProjectsException()

        # stacks of (parent_tile_id, subtree) we need to process
        # The project will constitute the root tile
        parents: List[Tuple[Union[int, None], entity_instance]] = [(None, projects[0])]
        while len(parents) > 0:
            (parent_tile_id, current_elem) = parents.pop(0)
            tile, new_parents = self.parse_tree(
                current_tile_id, parent_tile_id, current_elem
            )
            current_tile_id += 1
            self.send_ifc_tile_to_process(skt, tile)
            for p in new_parents:
                parents.append((tile.id, p))
        skt.send_multipart(
            [IfcWorkerMessage.FILE_READ.value, str(parameters["filename"]).encode()]
        )

    def write_tile(self, skt: zmq.Socket[bytes], content: List[bytes]) -> None:
        tile: IfcTile = pickle.loads(gzip.decompress(content[0]))
        print(f"processing job {tile.id} TODO")
        # TODO relevant transform
        np.identity(4).flatten("F")

        # build b3dm, write it
        # TODO dtype
        vertices = np.array([], dtype=np.float32)
        for f in tile.members:
            if f.mesh is not None:
                # TODO find better perf-wise (there is a copy each time)
                vertices = np.append(vertices, f.mesh.geom.verts)
        # no point in creating a b3dm if there is no geom in this tile
        has_content = False
        b3dm_path = None
        bbox = None
        if len(vertices) > 0:
            has_content = True
            print("GOING TO WRITE ", tile.id)
            b3dm_path = self.shared_metadata.out_folder / Path(f"{tile.id}.b3dm")
            faces = np.array([], dtype=np.uint8)
            for f in tile.members:
                if f.mesh is not None:
                    faces = np.append(faces, f.mesh.geom.faces)
            tile_content = B3dm.from_numpy_arrays(vertices, faces)
            vertices_view = vertices.reshape((-1, 3))
            maxes = vertices_view.max(0)
            mins = vertices_view.min(0)
            bbox = BoundingVolumeBox()
            bbox.set_from_mins_maxs(np.concatenate([mins, maxes]))
            tile_content.sync()
            tile_content.save_as(b3dm_path)

        # then create a tile of a tileset
        # calculate the geometric_error
        # - equal to the biggest elem in children tiles for instance ?
        # - or a percentage of size ?
        # calculate bounding_volume, aggregation of individual bbox
        # transform ?

        # tile = Tile(
        #     # TODO geometric_error
        #     geometric_error=10,
        #     # TODO we can calculate bounding volume once we have all the children
        #     bounding_volume=None,
        #     transform=transform,
        #     content_uri=b3dm_path,
        # )
        # and send it to main process, so that it can proceed
        # TODO send:
        # - bounding box of *content*
        # - smallest element in content
        # - id
        # - parent_id
        tile_metadata = IfcTileInfo(
            id=tile.id, parent_id=tile.parent_id, box=bbox, has_content=has_content
        )
        self.notify_tile_ready(skt, tile_metadata)

    def parse_elem(self, elem) -> Union[Mesh, None]:
        if hasattr(elem, "Representation") and elem.Representation is not None:
            try:
                shape = ifcopenshell.geom.create_shape(self.ifc_settings, elem)
                if shape is None:
                    return None
                materials = []
                for m in shape.geometry.materials:
                    materials.append(
                        Material(
                            diffuse=m.diffuse,
                            specular=m.specular,
                            specularity=m.specularity,
                            transparency=m.transparency,
                        )
                    )
                return Mesh(
                    geom=Geometry(
                        verts=shape.geometry.verts,
                        faces=shape.geometry.faces,
                    ),
                    materials=materials,
                )
            except RuntimeError as e:
                if e.args[0] == "Failed to process shape":
                    # this is apparently possible...
                    # TODO investigate if it is really a problem
                    print(f"Failed to process shape for id {elem.id()}")
                    return None
                else:
                    raise e

    def parse_tree(
        self, tile_id: int, parent_tile_id: Union[int, None], parent_elem
    ) -> Tuple[IfcTile, List]:
        # now breadth first traversal
        # queue objects with their parent
        # each time we encounter a IfcSpatialStructureElement, this creates a new tile

        parents = []
        stack = _get_children(parent_elem)
        # TODO
        # smallest_size = float("inf")
        parent_mesh = self.parse_elem(parent_elem)
        parent_feature = Feature(
            mesh=parent_mesh, properties=parent_elem.get_info(scalar_only=True)
        )
        # smallest_size = min(smallest_size, parent_elem.get_size())
        tile = IfcTile(id=tile_id, parent_id=parent_tile_id, members=[parent_feature])
        while len(stack) > 0:
            current = stack.pop(0)
            if current.is_a("IfcSpatialStructureElement"):
                parents.append(current)
            else:
                new_mesh = self.parse_elem(current)
                new_feat = Feature(
                    mesh=new_mesh, properties=current.get_info(scalar_only=True)
                )
                tile.members.append(new_feat)
                stack.extend(_get_children(current))

        return tile, parents

    def send_ifc_tile_to_process(self, skt: zmq.Socket[bytes], tile: IfcTile) -> None:
        skt.send_multipart(
            [
                IfcWorkerMessage.TILE_PARSED.value,
                # we send tile.id separately to avoid having to unpickle data too soon on the receiver side
                struct.pack(">I", tile.id),
                pickle.dumps(tile),
            ],
            copy=False,
        )

    def notify_tile_ready(self, skt, tile_metadata: IfcTileInfo) -> None:
        print("sending tile ready with metadata", tile_metadata)
        skt.send_multipart(
            [IfcWorkerMessage.TILE_READY.value, pickle.dumps(tile_metadata)]
        )


class IfcTiler(Tiler[IfcSharedMetadata, IfcTilerWorker]):
    name = b"ifc"

    root_aabb: npt.NDArray[np.float64]
    node_store: SharedNodeStore
    shared_metadata: IfcSharedMetadata
    files_to_read: List[Path]
    tiles_to_write: List[bytes]
    number_of_jobs: int
    verbosity: int
    cache_size: int

    # TODO some options might go to BaseTiler?
    def __init__(
        self,
        out_folder: Path,
        files: Union[List[Union[str, Path]], str, Path],
        cache_size: int,
        verbosity: int,
        number_of_jobs: int,
    ):
        super().__init__(out_folder, files)

        self.files_to_read = self.files.copy()
        self.files_being_read = []
        self.tiles_to_write = []
        self.cache_size = cache_size

        self.verbosity = verbosity
        self.number_of_jobs = number_of_jobs

        self.written_tiles_by_parent_id: dict[int, List[IfcTileInfo]] = {}
        # that's what we're going to build folks!
        self.tileset = TileSet()

    def initialization(
        self,
        working_dir: Path,
    ) -> None:
        print("Get file info")
        self.node_store = SharedNodeStore(working_dir)
        self.shared_metadata = IfcSharedMetadata(out_folder=self.out_folder)

    def get_worker(self) -> IfcTilerWorker:
        return IfcTilerWorker(self.shared_metadata)

    def get_tasks(
        self, startup: float
    ) -> Generator[Tuple[bytes, List[bytes]], None, None]:
        # yield from self.send_elem_to_process()
        # while self.state.can_add_reading_jobs ?
        while len(self.files_to_read) > 0:
            current_file = self.files_to_read.pop()
            self.files_being_read.append(current_file)
            yield self.send_file_to_read(current_file)
        while len(self.tiles_to_write) > 0:
            current_task = self.tiles_to_write.pop(0)
            yield self.send_tile_to_write(current_task)

    def send_tile_to_write(self, tile_id: bytes) -> Tuple[bytes, List[bytes]]:
        tile = self.node_store.get(tile_id)
        return IfcTilerMessage.WRITE_TILE.value, [tile]

    def send_file_to_read(self, filename: Path) -> Tuple[bytes, List[bytes]]:
        if self.verbosity >= 1:
            print(f"Sending {filename} to read to worker")
        return IfcTilerMessage.READ_FILE.value, [pickle.dumps({"filename": filename})]

    def add_tile_to_queue(self, tile_id: int, tile: bytes) -> None:
        id_in_bytes = str(tile_id).encode()
        self.node_store.put(id_in_bytes, tile)
        self.tiles_to_write.append(id_in_bytes)
        # TODO to store:
        # - smallest elem size (for geometric error of parent)
        # - id + parent_id
        # -
        # self.tiles.append(
        #     {
        #         "tile": tile,
        #     }
        # )

    def add_tile_to_tree(self, tile: IfcTileInfo) -> None:
        if tile.parent_id is None:
            # this is the root, let's add it right away
            content_uri = Path(f"{tile.id}.b3dm") if tile.has_content else None
            current_tile = Tile(content_uri=content_uri)
            if tile.box is None:
                current_tile.bounding_volume = BoundingVolumeBox()
            else:
                current_tile.bounding_volume = tile.box
            current_tile.extras["id"] = tile.id
            self.tileset.root_tile = current_tile
        else:
            if not tile.parent_id in self.written_tiles_by_parent_id:
                self.written_tiles_by_parent_id[tile.parent_id] = []
            self.written_tiles_by_parent_id[tile.parent_id].append(tile)

    def process_message(self, message_type: bytes, content: List[bytes]) -> bool:
        print("Received message", message_type)
        if message_type == IfcWorkerMessage.TILE_PARSED.value:
            tile_id = cast(int, struct.unpack(">I", content[0]))
            tile_byte = content[1]
            self.add_tile_to_queue(tile_id, tile_byte)
        elif message_type == IfcWorkerMessage.TILE_READY.value:
            tile_metadata: IfcTileInfo = pickle.loads(content[0])
            print("tile ready", tile_metadata)
            self.add_tile_to_tree(tile_metadata)
        elif message_type == IfcWorkerMessage.FILE_READ.value:
            read_filename = content[0]
            print("File has been read", read_filename)
        else:
            raise NotImplementedError(
                f"The command {message_type!r} is not implemented"
            )
        return True

    def add_children_to_tile(self, current_tile: Tile):
        print("do I have an id?", current_tile.extras)
        children = self.written_tiles_by_parent_id.get(current_tile.extras["id"])
        if children is not None:
            for child in children:
                content_uri = Path(f"{child.id}.b3dm") if child.has_content else None
                child_tile = Tile(content_uri=content_uri)
                child_tile.bounding_volume = BoundingVolumeBox()
                if child.box is not None:
                    child_tile.bounding_volume = child.box
                    current_tile.bounding_volume.add(child.box)
                child_tile.extras["id"] = child.id
                current_tile.children.append(child_tile)
                # then recurse
                self.add_children_to_tile(child_tile)

    def write_tileset(self) -> None:
        print("bbox?", self.tileset.root_tile.bounding_volume)
        self.add_children_to_tile(self.tileset.root_tile)
        # compute tile transform matrix
        tileset_path = self.out_folder / "tileset.json"
        with tileset_path.open("w") as f:
            f.write(self.tileset.to_json())

    def print_summary(self) -> None:
        print("Summary:")

    def print_debug(
        self, now: float, number_of_jobs: int, number_of_idle_clients: int
    ) -> None:
        print("debug log!")

    def memory_control(self) -> None:
        self.node_store.control_memory_usage(self.cache_size, self.verbosity)
