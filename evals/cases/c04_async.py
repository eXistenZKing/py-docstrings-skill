import asyncio
from collections.abc import Awaitable, Callable, Sequence
from typing import TypeVar

T = TypeVar("T")


async def gather_limited(
    factories: Sequence[Callable[[], Awaitable[T]]],
    *,
    limit: int = 10,
) -> list[T | BaseException]:
    semaphore = asyncio.Semaphore(limit)

    async def run(factory: Callable[[], Awaitable[T]]) -> T:
        async with semaphore:
            return await factory()

    return await asyncio.gather(
        *(run(f) for f in factories), return_exceptions=True
    )


async def wait_for_flag(flag: asyncio.Event, timeout: float) -> bool:
    try:
        await asyncio.wait_for(flag.wait(), timeout)
    except asyncio.TimeoutError:
        return False
    return True
