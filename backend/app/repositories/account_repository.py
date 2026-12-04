from pathlib import Path

from app.repositories.json_store import JsonStore


class AccountRepository:
    def __init__(self, path: Path | None = None) -> None:
        self._store = JsonStore("accounts.json", path)

    def data_path(self) -> Path:
        return self._store.path()

    def list_accounts(self) -> list[dict]:
        return self._store.load()

    def get(self, account_id: int) -> dict | None:
        return next((account for account in self.list_accounts() if account["id"] == account_id), None)

    def save(self, accounts: list[dict]) -> None:
        self._store.save(accounts)
