from fastapi import Depends, FastAPI
# from app.api.auth import current_account, customer, administrator, delivery_manager, delivery_or_admin
from app.api.auth import current_account, customer, delivery_or_admin
from app.api.routes import (
    account_route, restaurant_route, menu_item_route,
    order_route, shopping_cart_route, delivery_route, report_route,
)

ROUTERS = {
    "account":       account_route.router,
    "restaurant":    restaurant_route.router,
    "menu_item":     menu_item_route.router,
    "shopping_cart": shopping_cart_route.router,
    "order":         order_route.router,
    "delivery":      delivery_route.router,
    "report":        report_route.router,
}

ROUTER_POLICY = {
    "account":       [],                          
    "restaurant":    [],                          
    "menu_item":     [],                          
    "shopping_cart": [Depends(customer)],
    "order":         [Depends(current_account)],  
    "delivery":      [Depends(delivery_or_admin)],
    "report":        [Depends(current_account)],  
}


def apply_routers(application: FastAPI) -> None:
    for name, router in ROUTERS.items():
        application.include_router(router, dependencies=ROUTER_POLICY[name])