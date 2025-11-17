from types import TracebackType
from typing import Any, Optional, Union

import numpy as np
import numpy.typing as npt
import psycopg
from psycopg.rows import dict_row
from psycopg.sql import SQL, Composed, Identifier


class PostgreSQLClient:
    def __init__(self, conn_url: str):

        self.conn = psycopg.connect(conninfo=conn_url, row_factory=dict_row)

    def list_tables(self, schema_name: str) -> list[str]:
        query = """
            SELECT tablename
            FROM pg_catalog.pg_tables
            WHERE schemaname = %s
            -- AND tablename = 'e201500800_002'
            -- AND tablename = 's200906400_001'
            -- AND tablename = 'e199702500_001'
            -- AND tablename = 's202200700_002'
            ORDER BY tablename
            -- LIMIT 5
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (schema_name,))
            return [
                (
                    row["tablename"].decode()
                    if isinstance(row["tablename"], bytes)
                    else row["tablename"]
                )
                for row in cur.fetchall()
            ]

    def get_table_pk_tethys(self, table_name: str) -> str:
        query = """
            SELECT pk_tethys
            FROM surfac.surfac_decoup
            WHERE objnam = upper(replace(%s, '_', '-'))
        """
        result = self.execute_query(query, (table_name,))
        return result[0]["pk_tethys"] if result else ""

    def create_output_table_sonde(self, schema_name: str, table_name: str) -> None:
        query = SQL(
            """
            CREATE SCHEMA IF NOT EXISTS {schema}
        """
        ).format(schema=Identifier(schema_name))
        self.execute_query(query, commit=True)

        query = SQL(
            """
            DROP TABLE IF EXISTS {schema}.{table};
        """
        ).format(schema=Identifier(schema_name), table=Identifier(table_name))
        self.execute_query(query, commit=True)

        query = SQL(
            """
            CREATE TABLE {schema}.{table} (
                id SERIAL PRIMARY KEY,
                patch pcpatch(1)
            );
        """
        ).format(schema=Identifier(schema_name), table=Identifier(table_name))
        self.execute_query(query, commit=True)

    def create_index_output_table_sonde(
        self, schema_name: str, table_name: str
    ) -> None:
        query = SQL(
            """
            CREATE INDEX IF NOT EXISTS sonde_patch_idx
            ON {schema}.{table}
            USING GIST ((patch::geometry));
        """
        ).format(
            schema=Identifier(schema_name),
            table=Identifier(table_name),
        )
        self.execute_query(query, commit=True)

    def insert_points(
        self,
        schema_name: str,
        table_name: str,
        pk_tethys: int,
        coords: npt.NDArray[np.float32],
        pcid: int = 1,
    ) -> None:
        flat_values: list[float] = []
        for coord in coords:
            # print("coord", coord)
            x, y, z = coord
            flat_values.extend([pk_tethys, x, y, z])

        query = SQL(
            """
            INSERT INTO {schema}.{table} (patch)
            VALUES (PC_MakePatch(%s, ARRAY[{array}]));
        """
        ).format(
            schema=Identifier(schema_name),
            table=Identifier(table_name),
            array=SQL(",".join(map(str, flat_values))),
        )

        params = (pcid,)

        self.execute_query(query, params, commit=True)

    def get_table_column_count(self, schema_name: str, table_name: str) -> int:
        query = """
        SELECT COUNT(*)
        FROM information_schema.columns
        WHERE table_schema = %s
        AND table_name = %s;
        """
        result = self.execute_query(query, (schema_name, table_name))
        return int(result[0]["count"]) if result else 0

    def get_table_srid(self, schema_name: str, table_name: str) -> int:

        query = """
        SELECT Find_SRID(%s, %s, 'geom');
        """
        result = self.execute_query(query, (schema_name, table_name))
        return (
            int(result[0]["find_srid"]) if result[0]["find_srid"] is not None else 4326
        )

    def get_table_number_points(self, schema_name: str, table_name: str) -> int:
        query = SQL(
            """
            SELECT SUM(ST_NPoints(geom)) AS total_points
            FROM {schema}.{table}
        """
        ).format(
            schema=Identifier(schema_name),
            table=Identifier(table_name),
        )
        result = self.execute_query(query)
        return int(result[0]["total_points"])

    def get_table_extent(self, schema_name: str, table_name: str) -> dict[str, float]:
        query = SQL(
            """
            SELECT
                ST_XMin(extent) AS xmin,
                ST_YMin(extent) AS ymin,
                ST_ZMin(extent) AS zmin,
                ST_XMax(extent) AS xmax,
                ST_YMax(extent) AS ymax,
                ST_ZMax(extent) AS zmax
            FROM (
                SELECT ST_3DExtent(geom) AS extent
                FROM {schema}.{table}
            ) AS tmp;
        """
        ).format(
            schema=Identifier(schema_name),
            table=Identifier(table_name),
        )
        result = self.execute_query(query)
        return result[0]

    def execute_query(
        self,
        query: Union[str, Composed],
        params: Optional[tuple[Any, ...]] = None,
        commit: bool = False,
    ) -> list[dict[str, Any]]:
        with self.conn.cursor() as cur:
            try:
                cur.execute(query, params)
                if commit:
                    self.conn.commit()
                if cur.description:
                    return cur.fetchall()
                return []
            except Exception as e:
                self.conn.rollback()
                raise e

    def close(self) -> None:
        self.conn.close()

    def __enter__(self) -> "PostgreSQLClient":
        return self

    def __exit__(
        self,
        _exc_type: Optional[type[BaseException]],
        _exc_val: Optional[BaseException],
        _exc_tb: Optional[TracebackType],
    ) -> None:
        self.close()
        return None
