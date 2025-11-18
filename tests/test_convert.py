import os
from typing import Any, cast

import psycopg

from py3dtiles.convert import convert
from tests.conftest import POINTS_TABLE


def test_convert(setup_test_convert_db: Any) -> None:
    """compare the number of points at the input and output after conversion"""
    input_conn = cast(str, os.getenv("PYTEST_INPUT_CONN"))
    input_schema = cast(str, os.getenv("PYTEST_INPUT_SCHEMA"))
    output_conn = cast(str, os.getenv("PYTEST_OUTPUT_CONN"))
    output_schema = cast(str, os.getenv("PYTEST_OUTPUT_SCHEMA"))
    output_table = cast(str, os.getenv("PYTEST_OUTPUT_TABLE"))

    convert(
        input_conn=input_conn,
        input_schema=input_schema,
        output_conn=output_conn,
        output_schema=output_schema,
        output_table=output_table,
        overwrite=True,
        max_tile_size=10_000,
    )
    nb_points_start_first_table = len(POINTS_TABLE[0]["points"].split(","))
    nb_points_start_second_table = len(POINTS_TABLE[1]["points"].split(","))
    assert nb_points_start_first_table == 10
    assert nb_points_start_second_table == 15

    with psycopg.connect(output_conn, autocommit=True) as conn, conn.cursor() as cur:
        cur.execute(
            f"SELECT SUM(pc_numpoints(patch)) FROM {output_schema}.{output_table};"
        )
        row = cur.fetchone()
        if row is None or row[0] is None:
            raise ValueError("Query returned no result")
        total_points = row[0]
        assert (
            total_points == nb_points_start_first_table + nb_points_start_second_table
        )
