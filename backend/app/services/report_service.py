from typing import Protocol, get_args

from app.schemas.order import OrderStatus
from app.schemas.report import RestaurantRevenue, ItemPopularity, StatusCount

DELIVERED = "delivered"
CANCELLED = "cancelled"


class OrderSource(Protocol):
    """Reporting only needs to read every order, nothing else."""
    def order_repo_list_all(self) -> list[dict]: ...


def revenue_by_restaurant(orders: list[dict]) -> list[RestaurantRevenue]:
    """Add up the revenue of each restaurant, delivered orders only.

    Cancelled and in progress orders are not counted. A restaurant with no
    delivered orders is left out, not listed as 0.00. Uses the total that was
    saved on the order, not a new calculation from the menu, so a price change
    later does not change old revenue.

    return ```list[RestaurantRevenue]``` sorted by restaurant_id
    """
    totals: dict[int, float] = {}
    for order in orders:
        if order["status"] != DELIVERED:
            continue
        restaurant_id = order["restaurant_id"]
        totals[restaurant_id] = totals.get(restaurant_id, 0.0) + order["total"]
    return [RestaurantRevenue(restaurant_id=rid, revenue=round(revenue, 2))
            for rid, revenue in sorted(totals.items())]


def most_ordered_items(orders: list[dict]) -> list[ItemPopularity]:
    """Rank menu items by how many units were ordered.

    Counts units, not how many orders. Cancelled orders are not counted.
    Orders still in progress are counted, because the item was still ordered.
    Counted per (restaurant_id, item_id), so the same item id at two different
    restaurants stays separate. If the item name changed between orders, the
    newest name is used.

    Items with the same count are sorted by restaurant_id then item_id, so the
    order is always the same.

    return ```list[ItemPopularity]```
    """
    tally: dict[tuple[int, int], dict] = {}
    for order in orders:
        if order["status"] == CANCELLED:
            continue
        restaurant_id = order["restaurant_id"]
        for line in order["items"]:
            key = (restaurant_id, line["item_id"])
            entry = tally.setdefault(key, {"name": line["name"], "quantity": 0})
            entry["name"] = line["name"]
            entry["quantity"] += line["quantity"]

    rows = [ItemPopularity(restaurant_id=restaurant_id, item_id=item_id,
                           name=entry["name"], quantity_ordered=entry["quantity"])
            for (restaurant_id, item_id), entry in tally.items()]
    rows.sort(key=lambda row: (-row.quantity_ordered, row.restaurant_id, row.item_id))
    return rows


def order_counts_by_status(orders: list[dict]) -> list[StatusCount]:
    """Count how many orders are in each status.

    Every status is returned, including the ones with no orders, so empty data
    gives zeros instead of an empty list. A status that is not in OrderStatus
    raises KeyError instead of being skipped, because that means the saved data
    is wrong.

    return ```list[StatusCount]```
    """
    counts = {status: 0 for status in get_args(OrderStatus)}
    for order in orders:
        counts[order["status"]] += 1
    return [StatusCount(status=status, count=count) for status, count in counts.items()]


class ReportService:
    """Gets the orders from the source and passes them to the calculations."""

    def __init__(self, source: OrderSource):
        self.source = source

    def revenue(self) -> list[RestaurantRevenue]:
        return revenue_by_restaurant(self.source.order_repo_list_all())

    def popular_items(self) -> list[ItemPopularity]:
        return most_ordered_items(self.source.order_repo_list_all())

    def order_status_counts(self) -> list[StatusCount]:
        return order_counts_by_status(self.source.order_repo_list_all())