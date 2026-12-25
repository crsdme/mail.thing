import time
from typing import Any, Iterator

import httpx

from app.domain.exceptions import AppError


SENDPULSE_BASE_URL = "https://api.sendpulse.com"


class SendPulseClient:
    """Thin REST API client for SendPulse Bulk Email Service."""

    def __init__(self, client_id: str, client_secret: str, timeout: float = 30.0) -> None:
        self.client_id = client_id.strip()
        self.client_secret = client_secret.strip()
        self._http = httpx.Client(base_url=SENDPULSE_BASE_URL, timeout=timeout)
        self._token: str | None = None
        self._token_expires_at: float = 0.0

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "SendPulseClient":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()

    def authenticate(self) -> str:
        if self._token and time.time() < self._token_expires_at - 60:
            return self._token

        resp = self._http.post(
            "/oauth/access_token",
            json={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
            },
        )
        if resp.status_code != 200:
            raise AppError(
                f"Ошибка авторизации SendPulse ({resp.status_code}): проверьте Client ID и Client Secret",
                status_code=400,
            )
        data = resp.json()
        token = data.get("access_token")
        if not token:
            raise AppError("SendPulse не вернул access_token", status_code=400)
        self._token = token
        self._token_expires_at = time.time() + int(data.get("expires_in", 3600))
        return token

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        token = self.authenticate()
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {token}"

        for attempt in range(4):
            resp = self._http.request(method, path, headers=headers, **kwargs)
            if resp.status_code == 401 and attempt == 0:
                self._token = None
                headers["Authorization"] = f"Bearer {self.authenticate()}"
                continue
            if resp.status_code == 429 and attempt < 3:
                time.sleep(1.5 * (attempt + 1))
                continue
            if resp.status_code >= 400:
                detail = resp.text[:300]
                raise AppError(
                    f"Ошибка SendPulse API ({resp.status_code}): {detail}",
                    status_code=502,
                )
            return resp.json()

        raise AppError("Превышен лимит запросов SendPulse API (429)", status_code=429)

    def list_address_books(self) -> list[dict[str, Any]]:
        books: list[dict[str, Any]] = []
        offset = 0
        limit = 100
        while True:
            page = self._request(
                "GET", "/addressbooks", params={"limit": limit, "offset": offset}
            )
            if not isinstance(page, list) or not page:
                break
            books.extend(page)
            if len(page) < limit:
                break
            offset += limit
        return books

    def get_book_info(self, book_id: int) -> dict[str, Any]:
        res = self._request("GET", f"/addressbooks/{book_id}")
        if isinstance(res, list) and res:
            return res[0]
        if isinstance(res, dict):
            return res
        return {}

    def fetch_book_emails_page(
        self, book_id: int, offset: int, limit: int = 100
    ) -> list[dict[str, Any]]:
        page = self._request(
            "GET",
            f"/addressbooks/{book_id}/emails",
            params={"limit": limit, "offset": offset},
        )
        return page if isinstance(page, list) else []

    def iter_book_emails(
        self, book_id: int, page_size: int = 100
    ) -> Iterator[list[dict[str, Any]]]:
        offset = 0
        while True:
            page = self.fetch_book_emails_page(book_id, offset=offset, limit=page_size)
            if not page:
                break
            yield page
            if len(page) < page_size:
                break
            offset += page_size

    def create_address_book(self, name: str) -> int:
        res = self._request("POST", "/addressbooks", json={"bookName": name})
        book_id = res.get("id")
        if not book_id:
            raise AppError(f"SendPulse не вернул ID новой книги: {res}", status_code=502)
        return int(book_id)

    def add_emails_to_book(
        self, book_id: int, emails: list[dict[str, Any]]
    ) -> None:
        if not emails:
            return
        self._request(
            "POST",
            f"/addressbooks/{book_id}/emails",
            json={"emails": emails},
        )
