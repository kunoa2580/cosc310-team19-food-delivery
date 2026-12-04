from app.repositories.json_store import JsonStore


class MenuItemRepository:
    def __init__(self, data_path: str | None = None):
        self._store = JsonStore("menu_items.json", data_path)

    def _load(self) -> list[dict]:
        return self._store.load()

    def _save(self, records: list[dict]) -> None:
        self._store.save(records)

    def menu_repo_list(self, restaurant_id: int) -> list[dict]:
        return [item for item in self._load() if item["restaurant_id"] == restaurant_id]

    def menu_repo_get_by_id(self, restaurant_id: int, item_id: int) -> dict | None:
        for item in self.menu_repo_list(restaurant_id):
            if item["item_id"] == item_id:
                return item
        return None

    def menu_repo_get_by_keys(self, keys: set[tuple[int, int]]) -> dict[tuple[int, int], dict]:
        if not keys:
            return {}

        matches = {}
        for item in self._load():
            key = (item["restaurant_id"], item["item_id"])
            if key in keys:
                matches.setdefault(key, item)
        return matches

    def menu_repo_create(self, record: dict, restaurant_id: int) -> dict:
        menu_items = self._load()
        next_id = max((i["item_id"] for i in menu_items), default=0) + 1
        record = {**record, "item_id": next_id, "restaurant_id": restaurant_id}
        menu_items.append(record)
        self._save(menu_items)
        return record

    def menu_repo_update(self, restaurant_id: int, item_id: int, changes: dict) -> dict | None:
        menu_items = self._load()
        for mi in menu_items:
            if mi["restaurant_id"] == restaurant_id and mi["item_id"] == item_id:
                mi.update(changes)
                self._save(menu_items)
                return mi
        return None

    def menu_repo_delete(self, restaurant_id: int, item_id: int) -> bool:
        menu_items = self._load()

        for mi in menu_items:
            if mi["item_id"] == item_id and mi["restaurant_id"] == restaurant_id:
                menu_items.remove(mi)
                self._save(menu_items)
                return True
        return False
