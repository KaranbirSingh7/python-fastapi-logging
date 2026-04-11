import requests

from loguru import logger


# make sample call to some API
def make_api_call(url):
    try:
        response = requests.get(url)
        response.raise_for_status()  # Check if the request was successful

        logger.info(
            f"API call successful",
            extra={"url": url, "status_code": response.status_code},
        )

        return response.json()  # Return the JSON response
    except requests.exceptions.RequestException as e:
        logger.error(
            f"API call failed",
            extra={"url": url, "error": str(e)},
        )
        return None
