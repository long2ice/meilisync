import asyncio

import asyncmy

from conftest import client
from meilisync.settings import Sync
from meilisync.source.mysql import MySQL

index = client.index("mysql")


async def test_sync():
    conn = await asyncmy.connect(
        host="localhost",
        user="root",
        password="123456",
        port=3306,
        database="test",
    )
    async with conn.cursor() as cur:
        await cur.execute("DROP TABLE IF EXISTS test")
        await cur.execute(
            "CREATE TABLE IF NOT EXISTS test (id INT PRIMARY KEY, age INT, time timestamp NOT NULL)"
        )
        await cur.execute(
            "INSERT INTO test (id, age, time) VALUES (%s, %s, %s)",
            (1, 46, "1977-01-27 22:00:53"),
        )
        await conn.commit()
    await asyncio.sleep(2)
    ret = await index.get_documents()
    assert ret.results == [{"id": 1, "age": 46, "time": 223250453}]


async def test_get_full_data_decodes_json_columns():
    """A plain SELECT returns JSON columns as their raw text
    serialization, unlike the binlog stream (which decodes them
    natively) -- get_full_data must decode them itself so a full sync
    doesn't store JSON columns as strings in Meilisearch, see #109."""
    conn = await asyncmy.connect(
        host="localhost",
        user="root",
        password="123456",
        port=3306,
        database="test",
    )
    async with conn.cursor() as cur:
        await cur.execute("DROP TABLE IF EXISTS test_json")
        await cur.execute("CREATE TABLE test_json (id INT PRIMARY KEY, data JSON)")
        await cur.execute(
            "INSERT INTO test_json (id, data) VALUES (%s, %s)",
            (1, '{"a": 1, "b": [1, 2]}'),
        )
        await conn.commit()
    conn.close()

    source = MySQL(
        progress={},
        tables=["test_json"],
        host="localhost",
        user="root",
        password="123456",
        port=3306,
        database="test",
    )
    sync = Sync(table="test_json", pk="id", index="test_json")
    rows = [row async for batch in source.get_full_data(sync, 100) for row in batch]
    assert rows == [{"id": 1, "data": {"a": 1, "b": [1, 2]}}]
