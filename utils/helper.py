import httpx
from loguru import logger


async def make_api_call(url: str, timeout: float = 5.0):
    """Fetch JSON from an external URL with an explicit timeout."""
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(url)
            response.raise_for_status()

        logger.info(
            "API call successful",
            extra={"url": url, "status_code": response.status_code},
        )
        return response.json()
    except httpx.HTTPError as exc:
        logger.error(
            "API call failed",
            extra={"url": url, "error": str(exc)},
        )
        return None
