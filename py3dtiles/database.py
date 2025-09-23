from types import TracebackType
from typing import Any, Optional, Union
from urllib.parse import parse_qs, urlparse, urlunparse

import numpy as np
import numpy.typing as npt
import psycopg
from psycopg.rows import dict_row
from psycopg.sql import Composed


class PostgreSQLClient:
    def __init__(self, conn_url: str):
        self.conn_url, self.schema = self.parse_postgresql_url_and_extract_schema(
            conn_url
        )

        self.conn = psycopg.connect(conninfo=self.conn_url, row_factory=dict_row)

        with self.conn.cursor() as cur:
            cur.execute(f"SET search_path TO {self.schema},public")

    @staticmethod
    def parse_postgresql_url_and_extract_schema(url: str) -> tuple[str, str]:
        """
        Extrait le schéma de l'URL PostgreSQL si présent dans la query (?schema=...)
        et retourne l'URL sans ce paramètre + le nom du schéma.
        """
        parsed = urlparse(url)
        query = parse_qs(parsed.query)

        schema = query.pop("schema", ["public"])[0]

        # Reconstruct the URL without the schema parameter
        clean_query = "&".join(f"{k}={v[0]}" for k, v in query.items())
        cleaned_url = urlunparse(parsed._replace(query=clean_query))

        return cleaned_url, schema

    def list_tables(self) -> list[str]:
        query = """
            SELECT tablename
            FROM pg_catalog.pg_tables
            WHERE schemaname = %s
            -- AND tablename = 'e201500800_002'
            -- AND tablename = 's200906400_001'
            -- AND tablename = 'e199702500_001'
            -- AND tablename = 's202200700_002'
            ORDER BY tablename
            LIMIT 1;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (self.schema,))
            return [row["tablename"] for row in cur.fetchall()]

    def get_table_pk_tethys(self, table_name: str) -> str:
        query = """
            SELECT pk_tethys
            FROM surfac.surfac_decoup
            WHERE objnam = upper(replace(%s, '_', '-'))
        """
        result = self.execute_query(query, (table_name,))
        return result[0]["pk_tethys"] if result else ""

    def create_table_sonde(self) -> None:
        query = """
        DROP TABLE IF EXISTS public.sonde;
        CREATE TABLE public.sonde (
            id SERIAL PRIMARY KEY,
            patch pcpatch(1)
        );"""
        self.execute_query(query, commit=True)

    def create_index_table_sonde(self) -> None:
        query = """
        CREATE INDEX IF NOT EXISTS sonde_patch_idx ON public.sonde USING gist ((patch::geometry));
        """
        self.execute_query(query, commit=True)

    def insert_points(
        self,
        pk_tethys: int,
        coords: npt.NDArray[np.float32],
        pcid: int = 1,
    ) -> None:
        flat_values: list[float] = []
        for coord in coords:
            # print("coord", coord)
            x, y, z = coord
            flat_values.extend([pk_tethys, x, y, z])

        insert_query = f"""
            INSERT INTO public.sonde (patch)
            VALUES (PC_MakePatch({pcid}, ARRAY[{",".join(map(str, flat_values))}]));
        """
        self.execute_query(insert_query, commit=True)

    def get_table_column_count(self, table_name: str) -> int:
        query = """
        SELECT COUNT(*)
        FROM information_schema.columns
        WHERE table_schema = %s
        AND table_name = %s;
        """
        result = self.execute_query(query, (self.schema, table_name))
        return int(result[0]["count"]) if result else 0

    def get_table_srid(self, table_name: str) -> int:

        query = """
        SELECT Find_SRID(%s, %s, 'geom');
        """
        result = self.execute_query(query, (self.schema, table_name))
        return int(result[0]["find_srid"])

    def get_table_number_points(self, table_name: str) -> int:
        query = psycopg.sql.SQL(
            """
            SELECT SUM(ST_NPoints(geom)) AS total_points
            FROM {}.{}
        """
        ).format(
            psycopg.sql.Identifier(self.schema), psycopg.sql.Identifier(table_name)
        )
        result = self.execute_query(query)
        return int(result[0]["total_points"])

    def get_table_extent(self, table_name: str) -> dict[str, float]:
        query = psycopg.sql.SQL(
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
                FROM {}.{}
            ) AS tmp;
        """
        ).format(
            psycopg.sql.Identifier(self.schema), psycopg.sql.Identifier(table_name)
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
