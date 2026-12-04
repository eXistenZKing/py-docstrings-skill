from collections.abc import AsyncIterator, Iterator
from pathlib import Path


def read_batches(path: Path, size: int = 1000) -> Iterator[list[str]]:
    batch: list[str] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            batch.append(line)
            if len(batch) == size:
                yield batch
                batch = []
    if batch:
        yield batch


async def countdown(start: int, ticker) -> AsyncIterator[int]:
    for n in range(start, 0, -1):
        yield n
        await ticker()
