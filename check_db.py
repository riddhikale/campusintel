from pipeline.db import DATABASE_URL, engine
from sqlalchemy import inspect

print("Database:", DATABASE_URL)
tables = inspect(engine).get_table_names()
print("Tables:", sorted(tables))