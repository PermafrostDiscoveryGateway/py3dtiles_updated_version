import math
from pathlib import Path
from typing import Generator, Optional

import laspy
import numpy as np
from pyproj import CRS, Transformer

from py3dtiles.geom import Aabb, OffsetScale, Vec3
from py3dtiles.reader.base_reader import (
    PointcloudPortion,
    PointReaderMetadata,
    PortionDescription,
    Reader,
)


class LasReader(Reader):
    @staticmethod
    def get_metadata(path: Path, fraction: int = 100) -> PointReaderMetadata:
        pointcloud_file_portions = []

        with laspy.open(path) as f:
            point_count = f.header.point_count * fraction // 100

            _1M = min(point_count, 1_000_000)
            steps = math.ceil(point_count / _1M)
            for i in range(steps):
                pointcloud_file_portions.append(
                    PortionDescription(
                        filename=path,
                        portion=range(i * _1M, min(point_count, (i + 1) * _1M)),
                    )
                )

            crs_in: CRS = f.header.parse_crs()

        mins = Vec3.from_array(f.header.mins)
        maxs = Vec3.from_array(f.header.maxs)
        aabb = Aabb(min=mins, max=maxs)
        return PointReaderMetadata(
            portions=pointcloud_file_portions,
            aabb=aabb,
            crs_in=crs_in,
            point_count=point_count,
            avg_min=aabb.min,
        )

    @staticmethod
    def read(
        portion_desc: PortionDescription,
        offset_scale: OffsetScale,
        transformer: Optional[Transformer],
        color_scale: Optional[float],
    ) -> Generator[PointcloudPortion, None, None,]:
        """
        Reads points from a las file
        """
        portion = portion_desc.portion
        filename = portion_desc.filename
        with laspy.open(filename) as f:

            point_count = portion.stop - portion.start

            step = min(point_count, max(point_count // 10, 100_000))

            indices = list(range(math.ceil(point_count / step)))

            for index in indices:
                start_offset = portion.start + index * step
                num = min(step, portion.stop - start_offset)

                # read scaled values and apply offset
                f.seek(start_offset)
                points = next(f.chunk_iterator(num))

                x, y, z = points.x, points.y, points.z
                if transformer:
                    x, y, z = transformer.transform(x, y, z)

                x = (x + offset_scale.offset.x) * offset_scale.scale.x
                y = (y + offset_scale.offset.y) * offset_scale.scale.y
                z = (z + offset_scale.offset.z) * offset_scale.scale.z

                coords = np.vstack((x, y, z)).transpose()

                if offset_scale.rotation_matrix is not None:
                    # Apply transformation matrix (because the tile's transform will contain
                    # the inverse of this matrix)
                    coords = np.dot(coords, offset_scale.rotation_matrix)

                coords = np.ascontiguousarray(coords.astype(np.float32))

                # Read colors
                if "red" in f.header.point_format.dimension_names:
                    red = points["red"]
                    green = points["green"]
                    blue = points["blue"]
                else:
                    red = points["intensity"]
                    green = points["intensity"]
                    blue = points["intensity"]

                colors = np.vstack((red, green, blue)).transpose()

                if color_scale is not None:
                    colors = np.clip(colors * color_scale, 0, 65535)

                # NOTE las spec says rgb is 16bits by components
                # pnts are 8 bits (by default) by component, hence we divide by 256
                colors = (colors / 256).astype(np.uint8)

                if "classification" in f.header.point_format.dimension_names:
                    classification = np.array(
                        points["classification"], dtype=np.uint8
                    ).reshape(-1, 1)
                else:
                    classification = np.zeros((len(points.x), 1), dtype=np.uint8)

                yield PointcloudPortion(
                    coords=coords, colors=colors, classification=classification
                )
