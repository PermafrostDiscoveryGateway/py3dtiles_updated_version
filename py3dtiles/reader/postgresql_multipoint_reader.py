"""
Reads points from a database
"""

from collections.abc import Iterator
from typing import Any, Optional

import numpy as np
import numpy.typing as npt
from pyproj import Transformer

from py3dtiles.database import PostgreSQLClient
from py3dtiles.typing import (
    ExtraFieldsDescription,
    MetadataReaderType,
    OffsetScaleType,
    PortionItemType,
    PortionsTypePostgres,
)


def get_metadata(
    schema: str,
    table: str,
    color_scale: Optional[float] = None,
    postgresql_conn: str = "",
) -> MetadataReaderType:
    aabb = None
    point_count = 0

    with PostgreSQLClient(postgresql_conn) as db:
        feature_nb = db.get_table_column_count(schema_name=schema, table_name=table)
        srid = db.get_table_srid(schema_name=schema, table_name=table)
        point_count = db.get_table_number_points(schema_name=schema, table_name=table)
        extent = db.get_table_extent(schema_name=schema, table_name=table)
        aabb = np.array(
            [
                [extent["xmin"], extent["ymin"], extent["zmin"]],
                [extent["xmax"], extent["ymax"], extent["zmax"]],
            ]
        )
        chunk_size = 1000000

        pointcloud_file_portions: PortionsTypePostgres = []
        for start in range(0, point_count, chunk_size):
            end = min(start + chunk_size, point_count)
            pointcloud_file_portions.append((table, (start, end, start)))

        has_color = feature_nb >= 6

        # extra fields
        extra_fields: list[ExtraFieldsDescription] = [
            ExtraFieldsDescription(name="pk_tethys", dtype=np.dtype(np.uint32))
        ]

    if aabb is None:
        raise ValueError(f"There is no point in the table {table}")

    return {
        "portions": pointcloud_file_portions,
        "aabb": aabb,
        "crs_in": srid if srid else None,
        "point_count": point_count,
        "avg_min": aabb[0],
        "has_color": has_color,
        "extra_fields": extra_fields,
    }


def run(
    table: str,
    offset_scale: OffsetScaleType,
    portion: PortionItemType,
    transformer: Optional[Transformer],
    color_scale: Optional[float],
    with_rgb: bool,
    extra_fields: list[ExtraFieldsDescription],
    input_conn: str,
    input_schema: str,
    output_conn: str,
    output_schema: str,
    output_table: str,
) -> Iterator[
    tuple[
        npt.NDArray[np.float32],
        Optional[npt.NDArray[np.uint8]],
        dict[str, npt.NDArray[Any]],
    ],
]:
    with PostgreSQLClient(input_conn) as db:
        point_start, point_end, seek = portion
        point_count = point_end - point_start
        step = min(point_count, max(point_count // 10, 100_000))
        pk_tethys = db.get_table_pk_tethys(table)

        for local_offset in range(0, point_count, step):
            query = f"""
                SELECT
                    ST_X((ST_Dump(geom)).geom) AS x,
                    ST_Y((ST_Dump(geom)).geom) AS y,
                    ST_Z((ST_Dump(geom)).geom) AS z
                FROM {input_schema}.{table}
                OFFSET %s LIMIT %s
            """
            rows = db.execute_query(query, (seek + local_offset, step))

            if not rows:
                break

            points = np.zeros((len(rows), 3), dtype=np.float32)

            for i, row in enumerate(rows):
                points[i, 0] = row["x"]
                points[i, 1] = row["y"]
                points[i, 2] = row["z"]

            x, y, z = (points[:, c] for c in [0, 1, 2])

            if transformer:
                x, y, z = transformer.transform(x, y, z)

            x = (x + offset_scale[0][0]) * offset_scale[1][0]
            y = (y + offset_scale[0][1]) * offset_scale[1][1]
            z = (z + offset_scale[0][2]) * offset_scale[1][2]

            coords = np.vstack((x, y, z)).transpose()

            if offset_scale[2] is not None:
                coords = np.dot(coords, offset_scale[2])

            coords = np.ascontiguousarray(coords.astype(np.float32))

            # Pas de gestion de colors, intensity, classification dans cette version
            colors = np.empty((coords.shape[0], 3), dtype=np.uint8)
            extra_fields_data: dict[str, npt.NDArray[Any]] = {}

            for field in extra_fields:
                if field.name == "pk_tethys":
                    data = np.full(len(points), pk_tethys, dtype=np.uint32)

                extra_fields_data[field.name] = data
            yield coords, colors, extra_fields_data
