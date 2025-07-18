from urllib.parse import parse_qs, urlparse, urlunparse

import psycopg
from psycopg.rows import dict_row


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
            ORDER BY tablename
            -- LIMIT 3;
        """
        with self.conn.cursor() as cur:
            cur.execute(query, (self.schema,))
            return [row["tablename"] for row in cur.fetchall()]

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
        return result[0]["find_srid"]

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
        return result[0]["total_points"]

    def get_table_extent(self, table_name: str) -> int:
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
        self, query: str, params=None, commit: bool = False
    ) -> list[dict]:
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

    def close(self):
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, _exc_type, _exc_val, _exc_tb):
        self.close()
