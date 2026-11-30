"""Static checks on the SQL: it parses as BigQuery SQL and stays inside the dataset window."""
import pytest
import sqlglot

from src.analysis import REQUIRED
from src.config import DATASET, SQL_DIR

FILES = sorted(SQL_DIR.glob("*.sql"))


def test_every_required_output_has_a_query():
    assert [f.stem for f in FILES] == REQUIRED


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_parses_as_bigquery(path):
    sqlglot.parse_one(path.read_text(), read="bigquery")


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_reads_public_dataset_with_suffix_filter(path):
    sql = path.read_text()
    assert DATASET in sql
    assert "_TABLE_SUFFIX BETWEEN '20201101'" in sql, "limit scanned tables to the documented window"
