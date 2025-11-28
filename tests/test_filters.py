import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.analysis.advanced_filters import (
    FilterCondition,
    FilterGroup,
    SearchFilter,
    FilterOperator,
)


def test_filter_condition_to_sql():
    c = FilterCondition(field="title", operator=FilterOperator.CONTAINS, value="UFO")
    sql, params = c.to_sql()
    assert "%UFO%" in params[0] or params[0] == "%UFO%"
    assert "title" in sql


def test_filter_group_to_sql_and_search_query():
    f1 = FilterCondition(field="title", operator=FilterOperator.CONTAINS, value="orb")
    f2 = FilterCondition(
        field="domain", operator=FilterOperator.EQUALS, value="ufosite.com"
    )

    group = FilterGroup(conditions=[f1, f2], logic="AND")
    sql, params = group.to_sql()
    assert "(title LIKE ? )" or "title LIKE ?" in sql
    assert len(params) == 2

    sf = SearchFilter(groups=[group], limit=10, offset=0)
    q, p = sf.build_query()
    assert "WHERE" in q
    assert "LIMIT ? OFFSET ?" in q
    assert p[-2:] == [10, 0]
