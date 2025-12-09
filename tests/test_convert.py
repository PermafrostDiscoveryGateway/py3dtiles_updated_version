import os
from typing import Any, cast

import psycopg
from psycopg.errors import UndefinedColumn
from pytest import raises

from py3dtiles.convert import convert
from tests.conftest import POINTS_TABLE

input_conn = cast(str, os.getenv("PYTEST_INPUT_CONN"))
input_schema = cast(str, os.getenv("PYTEST_INPUT_SCHEMA"))
output_conn = cast(str, os.getenv("PYTEST_OUTPUT_CONN"))
output_schema = cast(str, os.getenv("PYTEST_OUTPUT_SCHEMA"))
output_table = cast(str, os.getenv("PYTEST_OUTPUT_TABLE"))


def test_convert(setup_test_convert_db: Any) -> None:
    """compare the number of points at the input and output after conversion"""

    convert(
        input_conn=input_conn,
        input_schema=input_schema,
        output_conn=output_conn,
        output_schema=output_schema,
        output_table=output_table,
        output_column="patch",
        output_pcid=1,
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
        # cleanup
        cur.execute(f"drop table {output_schema}.{output_table}")


def test_convert_different_pcid_and_column_name(setup_test_convert_db: Any) -> None:
    output_column = "patch2"
    convert(
        input_conn=input_conn,
        input_schema=input_schema,
        output_conn=output_conn,
        output_schema=output_schema,
        output_table=output_table,
        output_column="patch2",
        output_pcid=2,
        overwrite=True,
        max_tile_size=10_000,
        jobs=1,
    )
    nb_points_start_first_table = len(POINTS_TABLE[0]["points"].split(","))
    nb_points_start_second_table = len(POINTS_TABLE[1]["points"].split(","))
    assert nb_points_start_first_table == 10
    assert nb_points_start_second_table == 15

    with psycopg.connect(output_conn, autocommit=True) as conn, conn.cursor() as cur:
        with raises(UndefinedColumn):
            cur.execute(
                f"SELECT SUM(pc_numpoints(patch)) FROM {output_schema}.{output_table};"
            )
        cur.execute(
            f"select distinct pc_pcid({output_column}) from {output_schema}.{output_table}"
        )
        assert cur.rowcount == 1  # only one pcid should be present
        result = cur.fetchone()
        assert result == (2,)
        cur.execute(
            f"SELECT SUM(pc_numpoints({output_column})) FROM {output_schema}.{output_table};"
        )
        row = cur.fetchone()
        if row is None or row[0] is None:
            raise ValueError("Query returned no result")
        total_points = row[0]
        assert (
            total_points == nb_points_start_first_table + nb_points_start_second_table
        )
        cur.execute(
            f"select pc_get(pt) from {output_schema}.{output_table}, lateral pc_explode({output_column}) pt order by pc_get(pt, 'x')"
        )
        result2 = cur.fetchall()
        for i in range(10):
            res = result2[i][0]
            assert res[0] == 30160195
            assert res[1:4] == [i + 1, i + 2, i + 3]
        for i in range(10, 25):
            res = result2[i][0]
            assert res[0] == 20160195
            assert res[1:4] == [i + 1, i + 2, i + 3]
