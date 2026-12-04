import json

from app.repositories.json_store import JsonStore


class RestaurantRepository:
    def __init__(self, data_path: str | None = None):
        self._store = JsonStore("restaurants.json", data_path)

    def _load(self) -> list[dict]:
        path = self._store.path()
        if not path.exists():
            return []

        with path.open(encoding="utf-8") as source:
            return json.load(source)

    def _save(self, restaurants: list[dict]) -> None:
        self._store.save(restaurants)

    def restaurant_repo_list(self) -> list[dict]:
        return self._load()

    def restaurant_repo_get_by_id(self, restaurant_id: int) -> dict | None:
        for restaurant in self._load():
            if restaurant["id"] == restaurant_id:
                return restaurant
        return None

    def restaurant_repo_create(self, restaurant_data: dict) -> dict:
        restaurants = self._load()

        next_id = max(
            (restaurant["id"] for restaurant in restaurants),
            default=0
        ) + 1

        restaurant = {
            "id": next_id,
            **restaurant_data
        }

        restaurants.append(restaurant)
        self._save(restaurants)

        return restaurant

    def restaurant_repo_delete_by_id(self, restaurant_id: int) -> bool:
        restaurants = self._load()

        for restaurant in restaurants:
            if restaurant["id"] == restaurant_id:
                restaurants.remove(restaurant)
                self._save(restaurants)
                return True

        return False

    def restaurant_repo_update_by_id(self, restaurant_id: int, updates: dict) -> dict | None:
        restaurants = self._load()
        for restaurant in restaurants:
            if restaurant["id"] == restaurant_id:
                restaurant.update({restaurant_key: value for restaurant_key, value in updates.items() if restaurant_key != "id"})
                self._save(restaurants)
                return restaurant
        return None
