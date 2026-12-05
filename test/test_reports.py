from app.repositories.order_repository import OrderRepository
from app.services.report_service import ReportService


def test_reports_calculate_from_saved_orders(tmp_path):
    orders = OrderRepository()
    # Save restaurant 2 first so equal quantities exercise the documented tie order.
    records = [
        (2, "delivered", 4, "Salad", 9.00, 2),
        (1, "delivered", 2, "Tea", 3.50, 2),
        (1, "delivered", 3, "Soup", 6.00, 1),
        (1, "cancelled", 5, "Pasta", 12.00, 10),
        (2, "placed", 6, "Wrap", 8.00, 1),
    ]
    for restaurant_id, status, item_id, name, price, quantity in records:
        orders.order_repo_create({
            "customer_id": 1,
            "restaurant_id": restaurant_id,
            "status": status,
            "created_at": "2026-12-03T12:00:00+00:00",
            "items": [{"item_id": item_id, "name": name, "unit_price": price, "quantity": quantity}],
            "total": price * quantity,
        })

    order_file = tmp_path / "orders.json"
    before = order_file.read_bytes()
    reports = ReportService(orders)

    assert [(row.restaurant_id, row.revenue) for row in reports.revenue()] == [(1, 13.00), (2, 18.00)]
    assert [(row.restaurant_id, row.item_id, row.quantity_ordered) for row in reports.popular_items()] == [
        (1, 2, 2),
        (2, 4, 2),
        (1, 3, 1),
        (2, 6, 1),
    ]
    assert {row.status: row.count for row in reports.order_status_counts()} == {
        "placed": 1,
        "confirmed": 0,
        "preparing": 0,
        "ready": 0,
        "out_for_delivery": 0,
        "delivered": 3,
        "cancelled": 1,
    }
    assert order_file.read_bytes() == before


def test_reports_with_no_orders_return_empty_or_zero_results():
    reports = ReportService(OrderRepository())

    assert reports.revenue() == []
    assert reports.popular_items() == []
    counts = reports.order_status_counts()
    assert counts
    assert all(row.count == 0 for row in counts)
