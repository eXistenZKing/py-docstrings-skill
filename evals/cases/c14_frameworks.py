import click
from fastapi import APIRouter, Depends, HTTPException

from .deps import get_current_user, get_repo

router = APIRouter(prefix="/orders")


@router.post("/{order_id}/cancel", status_code=204)
async def cancel_order(order_id: int, user=Depends(get_current_user), repo=Depends(get_repo)) -> None:
    order = await repo.get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Not your order")
    if order.status == "cancelled":
        return
    if order.status == "shipped":
        raise HTTPException(status_code=409, detail="Order already shipped")
    await repo.set_status(order_id, "cancelled")


@click.command()
@click.option("--days", default=30, show_default=True)
@click.option("--dry-run", is_flag=True)
def purge(days: int, dry_run: bool) -> None:
    from .storage import delete_older_than, list_older_than

    files = list_older_than(days)
    if dry_run:
        for f in files:
            click.echo(f)
        return
    deleted = delete_older_than(days)
    click.echo(f"deleted {deleted} files")
