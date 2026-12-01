import json

from app.repositories.order_repository import OrderRepository

sample = {
    "customer_id": 1,
    "restaurant_id": 1,
    "items": [{"item_id": 2, "name": "Iced Peach Black Tea Lemonade", "unit_price": 4.99, "quantity": 2}],
    "total": 9.98,
    "status": "placed",
    "created_at": "2026-11-10T00:00:00+00:00",
}


def test_order_repo_create_assigns_first_id():
    repo = OrderRepository()
    created = repo.order_repo_create(sample)
    assert created["order_id"] == 1
    assert created["customer_id"] == 1
    assert created["items"] == sample["items"]


def test_order_repo_create_ids_increase():
    repo = OrderRepository()
    first = repo.order_repo_create(sample)
    second = repo.order_repo_create(sample)
    assert second["order_id"] == first["order_id"] + 1


def test_order_repo_get_by_id():
    repo = OrderRepository()
    created = repo.order_repo_create(sample)
    assert repo.order_repo_get_by_id(created["order_id"]) == created


def test_order_repo_get_by_id_not_found():
    repo = OrderRepository()
    assert repo.order_repo_get_by_id(999) is None


def test_order_repo_persists_across_instances():
    created = OrderRepository().order_repo_create(sample)
    restarted = OrderRepository()
    assert restarted.order_repo_get_by_id(created["order_id"]) == created
    assert restarted.order_repo_create(sample)["order_id"] == created["order_id"] + 1


def test_order_repo_uses_injected_path(tmp_path):
    path = tmp_path / "custom_orders.json"
    repo = OrderRepository(data_path=str(path))
    repo.order_repo_create(sample)
    assert len(json.loads(path.read_text())) == 1


def test_order_repo_list_by_customer():
    repo = OrderRepository()
    mine = repo.order_repo_create(sample)
    other = repo.order_repo_create({**sample, "customer_id": 2})
    mine_again = repo.order_repo_create(sample)
    assert repo.order_repo_list_by_customer(1) == [mine, mine_again]
    assert repo.order_repo_list_by_customer(2) == [other]


def test_order_repo_list_by_customer_none():
    repo = OrderRepository()
    assert repo.order_repo_list_by_customer(999) == []



# Regression: an empty orders.json used to make order history and checkout return 500.
def test_order_repo_works_when_orders_file_is_empty(tmp_path):
    path = tmp_path / "orders.json"
    path.write_text("", encoding="utf-8")
    repo = OrderRepository(data_path=str(path))
    assert repo.order_repo_list_by_customer(1) == []
    assert repo.order_repo_create(sample)["order_id"] == 1

def test_order_repo_delete_removes_only_that_order():
    repo = OrderRepository()
    first = repo.order_repo_create(sample)
    second = repo.order_repo_create(sample)
    assert repo.order_repo_delete(first["order_id"]) is True
    assert repo.order_repo_get_by_id(first["order_id"]) is None
    assert repo.order_repo_get_by_id(second["order_id"]) == second


def test_order_repo_delete_unknown_id_returns_false():
    repo = OrderRepository()
    created = repo.order_repo_create(sample)
    assert repo.order_repo_delete(999) is False
    assert repo.order_repo_get_by_id(created["order_id"]) == created

def test_order_repo_update_changes_only_that_order():
    repo = OrderRepository()
    first = repo.order_repo_create(sample)
    second = repo.order_repo_create(sample)
    updated = repo.order_repo_update(first["order_id"], {"status": "confirmed"})
    assert updated["status"] == "confirmed"
    assert repo.order_repo_get_by_id(first["order_id"])["status"] == "confirmed"
    assert repo.order_repo_get_by_id(second["order_id"]) == second


def test_order_repo_update_unknown_id_returns_none():
    repo = OrderRepository()
    created = repo.order_repo_create(sample)
    assert repo.order_repo_update(999, {"status": "confirmed"}) is None
    assert repo.order_repo_get_by_id(created["order_id"]) == created