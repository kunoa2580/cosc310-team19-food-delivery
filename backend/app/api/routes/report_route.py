from typing import TypeVar

from fastapi import APIRouter, Depends

from app.api.auth import administrator, restaurant_or_admin
from app.repositories.order_repository import OrderRepository
from app.schemas.account import AccountRead
from app.schemas.report import RestaurantRevenue, ItemPopularity, StatusCount
from app.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])
service = ReportService(OrderRepository())

RESPONSES = {
    401: {"description": "Missing, invalid, or expired session"},
    403: {"description": "Account does not have the required role"},
}

ReportRow = TypeVar("ReportRow", RestaurantRevenue, ItemPopularity)


def _visible_report_rows(rows: list[ReportRow], account: AccountRead) -> list[ReportRow]:
    if account.role == "admin":
        return rows
    return [row for row in rows if row.restaurant_id in account.restaurant_ids]


@router.get(
    "/revenue",
    response_model=list[RestaurantRevenue],
    responses=RESPONSES,
    summary="Retrieve revenue grouped by restaurant for the signed-in account",
    description="Only delivered orders are counted. Cancelled and in progress orders are not "
                "included. Restaurants with no delivered orders are not listed. An admin sees "
                "every restaurant, a restaurant account sees only its own.",
)
def report_revenue(
    account: AccountRead = Depends(restaurant_or_admin),
) -> list[RestaurantRevenue]:
    return _visible_report_rows(service.revenue(), account)


@router.get(
    "/popular-items",
    response_model=list[ItemPopularity],
    responses=RESPONSES,
    summary="Retrieve menu items ranked by how many were ordered",
    description="Counts how many units were ordered, not how many orders. Cancelled orders are "
            "not counted. Items with the same count are sorted by restaurant id then item id. "
            "An admin sees every restaurant, a restaurant account sees only its own.",
)
def report_popular_items(
    account: AccountRead = Depends(restaurant_or_admin),
) -> list[ItemPopularity]:
    return _visible_report_rows(service.popular_items(), account)


@router.get(
    "/order-status",
    response_model=list[StatusCount],
    responses=RESPONSES,
    summary="Retrieve order counts grouped by status",
    description="Administrators can see every order status, including statuses with no orders.",
)
def report_order_status(account: AccountRead = Depends(administrator)) -> list[StatusCount]:
    return service.order_status_counts()
