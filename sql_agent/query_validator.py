
import re

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


def read_only_select(query: str) -> str:
    sql = query.strip()
    if sql.startswith("```"):
        match = re.fullmatch(
            r"```(?:sql|mysql)?\s*(.*?)\s*```",
            sql,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if match is None:
            raise ValueError("The generated SQL code fence is malformed.")
        sql = match.group(1).strip()

    try:
        statements = [statement for statement in sqlglot.parse(sql, read="mysql") if statement]
    except ParseError as error:
        raise ValueError("The generated SQL could not be parsed.") from error

    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        raise ValueError("Only a single SELECT query is allowed.")

    statement = statements[0]
    if statement.find(exp.Into) or statement.find(exp.Lock):
        raise ValueError("SELECT INTO and locking clauses are not allowed.")

    return statement.sql(dialect="mysql")

