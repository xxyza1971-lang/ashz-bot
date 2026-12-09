from pathlib import Path

import asyncpg

import config

pool: asyncpg.Pool | None = None


async def init() -> None:
    global pool
    pool = await asyncpg.create_pool(config.DATABASE_URL, min_size=1, max_size=5)
    schema = (Path(__file__).parent / "schema.sql").read_text(encoding="utf-8")
    async with pool.acquire() as conn:
        await conn.execute(schema)


async def close() -> None:
    if pool:
        await pool.close()


async def upsert_user(user_id: int, username: str | None, full_name: str) -> bool:
    """يسجل المستخدم وينشئ محفظته. يرجع True إذا كان جديداً."""
    async with pool.acquire() as conn:
        async with conn.transaction():
            row = await conn.fetchrow(
                "INSERT INTO users (id, username, full_name) VALUES ($1,$2,$3) "
                "ON CONFLICT (id) DO UPDATE SET username=$2, full_name=$3 "
                "RETURNING (xmax = 0) AS is_new, is_banned",
                user_id, username, full_name)
            await conn.execute(
                "INSERT INTO wallets (user_id) VALUES ($1) ON CONFLICT DO NOTHING", user_id)
    return row["is_new"]


async def is_banned(user_id: int) -> bool:
    async with pool.acquire() as conn:
        return bool(await conn.fetchval("SELECT is_banned FROM users WHERE id=$1", user_id))


async def platforms() -> list[asyncpg.Record]:
    async with pool.acquire() as conn:
        return await conn.fetch(
            "SELECT * FROM platforms WHERE is_active ORDER BY sort, id")


async def platform_by_slug(slug: str):
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT * FROM platforms WHERE slug=$1 AND is_active", slug)


async def services_of(platform_id: int) -> list[asyncpg.Record]:
    async with pool.acquire() as conn:
        return await conn.fetch(
            "SELECT * FROM services WHERE platform_id=$1 AND is_active ORDER BY id",
            platform_id)


async def service(service_id: int):
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT s.*, p.slug AS platform_slug FROM services s "
            "JOIN platforms p ON p.id=s.platform_id "
            "WHERE s.id=$1 AND s.is_active", service_id)


async def balance(user_id: int) -> int:
    async with pool.acquire() as conn:
        return await conn.fetchval(
            "SELECT balance_iqd FROM wallets WHERE user_id=$1", user_id) or 0


async def last_transactions(user_id: int, limit: int = 8):
    async with pool.acquire() as conn:
        return await conn.fetch(
            "SELECT * FROM transactions WHERE user_id=$1 ORDER BY id DESC LIMIT $2",
            user_id, limit)


async def user_orders(user_id: int, limit: int = 10):
    async with pool.acquire() as conn:
        return await conn.fetch(
            "SELECT o.id, o.status, o.total_iqd, s.title FROM orders o "
            "JOIN services s ON s.id=o.service_id WHERE o.user_id=$1 "
            "ORDER BY o.id DESC LIMIT $2", user_id, limit)


async def user_info(user_id: int):
    async with pool.acquire() as conn:
        return await conn.fetchrow(
            "SELECT u.*, (SELECT COUNT(*) FROM orders WHERE user_id=u.id) AS orders_count "
            "FROM users u WHERE u.id=$1", user_id)
