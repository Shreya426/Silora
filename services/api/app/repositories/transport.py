"""Share sockets across calls while keeping authorization and cookie jars request-local."""

import httpx


class BorrowedTransport(httpx.BaseTransport):
    def __init__(self, pool: httpx.HTTPTransport):
        self.pool = pool

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        return self.pool.handle_request(request)

    def close(self) -> None:
        # The FastAPI lifespan owns the underlying pool.
        pass


def publish(
    pool: httpx.BaseTransport | None,
    url: str,
    *,
    headers: dict[str, str],
    timeout: int,
    json: dict[str, object],
) -> httpx.Response:
    with httpx.Client(transport=pool, trust_env=False, timeout=timeout) as client:
        return client.post(url, headers=headers, json=json)
