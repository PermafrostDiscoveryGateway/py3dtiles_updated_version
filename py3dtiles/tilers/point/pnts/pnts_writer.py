from __future__ import annotations

import pickle
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
from numpy import typing as npt

from py3dtiles.database import PostgreSQLClient

if TYPE_CHECKING:
    from py3dtiles.tilers.point.node import DummyNode, Node


def points_to_pgpointcloud_database(
    output_conn: str,
    output_schema: str,
    output_table: str,
    output_pcid: int,
    output_column: str,
    points: npt.NDArray[np.float64],
    pk_tethys: npt.NDArray[np.int32],
) -> tuple[int, None]:
    """Insert points into a PostgreSQL database using the pgpointcloud format.

    :param output_conn: PostgreSQL connection string
    :type output_conn: str
    :param output_schema: Output schema containing table with points in pg_pointcloud format
    :type output_schema: str
    :param output_table: Output table containing points in pg_pointcloud format
    :type output_table: str
    :param output_pcid: The output pcid
    :param output_column: The output column name in the output table
    :param points: List of points
    :type points: Points
    :param pk_tethys: pk_tethys id
    :type pk_tethys: int
    :return: Number of points and None
    :rtype: int, None
    """
    with PostgreSQLClient(output_conn) as db:
        db.insert_points(
            schema_name=output_schema,
            table_name=output_table,
            column_name=output_column,
            pcid=output_pcid,
            pk_tethys=pk_tethys,
            coords=points,
        )

    return len(points), None


def node_to_pnts(
    name: bytes,
    node: Node | DummyNode,
    out_folder: Path,
    output_conn: str = "",
    output_schema: str = "",
    output_table: str = "",
    output_pcid: int = 1,
    output_column: str = "",
    transformer: bytes | None = None,
) -> int:
    points = node.get_points()

    if points is None or len(points.positions) == 0:
        return 0

    if transformer is None:
        raise ValueError("Transformer is None, unexpected!")

    if "pk_tethys" in points.extra_fields:
        loaded = pickle.loads(transformer)
        transformer_array: npt.NDArray[np.float32] = loaded.transpose()

        xyz = points.positions
        xyzw = np.hstack((xyz, np.ones((xyz.shape[0], 1), dtype=xyz.dtype)))
        xyz = np.dot(xyzw, transformer_array.astype(xyz.dtype))[:, :3]

        pk_tethys = points.extra_fields["pk_tethys"]
        point_nb, _ = points_to_pgpointcloud_database(
            output_conn=output_conn,
            output_schema=output_schema,
            output_table=output_table,
            output_pcid=output_pcid,
            output_column=output_column,
            points=xyz,
            pk_tethys=pk_tethys,
        )
    else:
        raise ValueError("pk_tethys not found in extra_fields")

    return point_nb
