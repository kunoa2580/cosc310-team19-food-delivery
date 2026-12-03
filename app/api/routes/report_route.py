from fastapi import APIRouter, Depends

from app.api.auth import restaurant_or_admin, delivery_or_admin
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




class report_route:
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
        rows = service.revenue()
        if account.role == "admin":
            return rows
        return [row for row in rows if row.restaurant_id in account.restaurant_ids]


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
        rows = service.popular_items()
        if account.role == "admin":
            return rows
        return [row for row in rows if row.restaurant_id in account.restaurant_ids]


    @router.get(
        "/order-status",
        response_model=list[StatusCount],
        responses=RESPONSES,
        summary="Retrieve order counts grouped by status",
        description="Returns every status, including the ones with no orders.",
    )
    def report_order_status(account: AccountRead = Depends(delivery_or_admin),)  -> list[StatusCount]:
        return service.order_status_counts()


    