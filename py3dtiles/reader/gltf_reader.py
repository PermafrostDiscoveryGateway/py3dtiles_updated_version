import struct
from pathlib import Path
from typing import Generator, Optional, Tuple

import numpy as np
import numpy.typing as npt
from pygltflib import GLTF2
from pyproj import Transformer

from py3dtiles.typing import MetadataReaderType, OffsetScaleType, PortionItemType


def get_metadata(path: Path, fraction: int = 100) -> MetadataReaderType:

    aabb = None
    count = 0

    # see https://gitlab.com/dodgyville/pygltflib#reading-vertex-data-from-a-primitive-andor-getting-bounding-sphere
    gltf = GLTF2().load(path)

    pointcloud_file_portions = []
    for mesh_idx, mesh in enumerate(gltf.meshes):
        for primitive_idx, primitive in enumerate(mesh.primitives):
            # get the binary data for this mesh primitive from the buffer
            xyz_accessor = gltf.accessors[primitive.attributes.POSITION]
            xyz_buffer_view = gltf.bufferViews[xyz_accessor.bufferView]
            xyz_buffer = gltf.buffers[xyz_buffer_view.buffer]
            xyz_data = gltf.get_data_from_buffer_uri(xyz_buffer.uri)
            rgb_accessor = gltf.accessors[primitive.attributes.COLOR_0]

            # 4 bytes for x, 4 bytes for y, 4 bytes for z
            # 4 bytes for red, 4 bytes for green, 4 bytes for blue
            # 4 additional bytes for intensity if rgb_accessor type is 'VEC4'
            # rgb_accessor is VEC4 if the gltf contains intensity, VEC3 otherwise
            N_BYTE_FOR_EACH_DATA = 4
            n_bytes = (7 if rgb_accessor.type == "VEC4" else 6) * N_BYTE_FOR_EACH_DATA

            vertices = []

            # pull each vertex from the binary buffer and convert it into a tuple of python floats
            for i in range(xyz_accessor.count):
                xyz_index = (
                    xyz_buffer_view.byteOffset + xyz_accessor.byteOffset + i * n_bytes
                )
                xyz_chunk_data = xyz_data[
                    xyz_index : xyz_index + 3 * N_BYTE_FOR_EACH_DATA
                ]
                xyz_chunk_vertex = struct.unpack("<fff", xyz_chunk_data)
                vertices.append(xyz_chunk_vertex)

            count += xyz_accessor.count
            primitive_aabb = np.array(
                [np.min(np.array(vertices), axis=0), np.max(np.array(vertices), axis=0)]
            )

            # Update aabb
            if aabb is None:
                aabb = primitive_aabb
            else:
                aabb[0] = np.minimum(aabb[0], primitive_aabb[0])
                aabb[1] = np.maximum(aabb[1], primitive_aabb[1])

            portion: PortionItemType = (xyz_accessor.count, mesh_idx, primitive_idx)
            pointcloud_file_portions.append((str(path), portion))

    if aabb is None:
        raise ValueError(f"There is no point in the file {path}")

    return {
        "portions": pointcloud_file_portions,
        "aabb": aabb,
        "crs_in": None,
        "point_count": count,
        "avg_min": aabb[0],
    }


def run(
    filename: str,
    offset_scale: OffsetScaleType,
    portion: PortionItemType,
    transformer: Optional[Transformer],
    color_scale: Optional[float],
) -> Generator[
    Tuple[npt.NDArray[np.float32], npt.NDArray[np.uint8], npt.NDArray[np.uint8]],
    None,
    None,
]:

    gltf = GLTF2().load(filename)
    point_count, mesh_idx, primitive_idx = portion

    primitive = gltf.meshes[mesh_idx].primitives[primitive_idx]
    xyz_accessor = gltf.accessors[primitive.attributes.POSITION]
    xyz_buffer_view = gltf.bufferViews[xyz_accessor.bufferView]
    xyz_buffer = gltf.buffers[xyz_buffer_view.buffer]
    xyz_data = gltf.get_data_from_buffer_uri(xyz_buffer.uri)
    rgb_accessor = gltf.accessors[primitive.attributes.COLOR_0]
    rgb_buffer_view = gltf.bufferViews[rgb_accessor.bufferView]
    rgb_buffer = gltf.buffers[rgb_buffer_view.buffer]
    rgb_data = gltf.get_data_from_buffer_uri(rgb_buffer.uri)

    # 4 bytes for x, 4 bytes for y, 4 bytes for z
    # 4 bytes for red, 4 bytes for green, 4 bytes for blue
    # 4 additional bytes for intensity if rgb_accessor type is 'VEC4'
    # rgb_accessor may be VEC3 or VEC4 if the gltf contains intensity
    N_BYTE_FOR_EACH_DATA = 4
    n_bytes = (7 if rgb_accessor.type == "VEC4" else 6) * N_BYTE_FOR_EACH_DATA

    coords = np.zeros((point_count, 3), dtype=np.float32)
    colors = np.zeros((point_count, 3), dtype=np.uint8)
    classification = np.zeros((point_count, 1), dtype=np.uint8)

    # pull each vertex from the binary buffer and convert it into a tuple of python floats
    for i in range(xyz_accessor.count):
        xyz_index = xyz_buffer_view.byteOffset + xyz_accessor.byteOffset + i * n_bytes
        rgb_index = rgb_buffer_view.byteOffset + rgb_accessor.byteOffset + i * n_bytes
        xyz_chunk_data = xyz_data[xyz_index : xyz_index + 3 * N_BYTE_FOR_EACH_DATA]
        rgb_chunk_data = rgb_data[rgb_index : rgb_index + 3 * N_BYTE_FOR_EACH_DATA]
        # i_chunk_data = rgb_data[rgb_index+12:rgb_index+16]
        # convert from base64 to three floats
        coords[i] = struct.unpack("<fff", xyz_chunk_data)
        colors[i] = [
            int(round(rgb * 255)) for rgb in struct.unpack("<fff", rgb_chunk_data)
        ]

    # Handle classification with the following material:
    # https://github.com/CesiumGS/glTF/blob/3d-tiles-next/extensions/2.0/Vendor/EXT_mesh_features/README.md
    yield coords, colors, classification
