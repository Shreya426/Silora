import httpx


def database_status(response: httpx.Response) -> dict[str, str | int]:
    """Only expose known diagnostic codes, never database messages or values."""
    status = response.status_code
    if response.is_success:
        return {"upstream_status": status}
    try:
        body = response.json()
    except ValueError:
        body = None
    code = body.get("code") if isinstance(body, dict) else None
    known = {"PGRST202", "PGRST301", "PGRST002", "42501", "42P01", "42883", "57014"}
    return {
        "upstream_status": status,
        "database_code": code if isinstance(code, str) and code in known else "other",
    }
