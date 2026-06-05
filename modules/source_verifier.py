from __future__ import annotations

import re
import requests

HF_REPOSITORY_PATTERN = re.compile(
    r"https?://huggingface\.co/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)",
    re.I
)

def verify_source_url(url: str | None, timeout: int = 5) -> dict:
    """Verify if the Hugging Face source URL is valid and reachable.

    Returns a dictionary indicating reachability, status message, and HTTP code.
    """
    if not url:
        return {
            "reachable": False,
            "status": "Skipped (no URL provided)",
            "http_code": None
        }

    match = HF_REPOSITORY_PATTERN.search(url)
    if not match:
        return {
            "reachable": False,
            "status": "Skipped (not a HuggingFace URL)",
            "http_code": None
        }

    normalized_url = f"https://huggingface.co/{match.group(1)}"

    try:
        # Perform a HEAD request to check availability efficiently
        response = requests.head(normalized_url, timeout=timeout, allow_redirects=True)
        if response.status_code == 200:
            return {
                "reachable": True,
                "status": "Reachable",
                "http_code": 200
            }
        elif response.status_code == 404:
            return {
                "reachable": False,
                "status": "Not Found (404)",
                "http_code": 404
            }
        else:
            return {
                "reachable": False,
                "status": f"HTTP {response.status_code}",
                "http_code": response.status_code
            }
    except requests.RequestException:
        return {
            "reachable": False,
            "status": "Unreachable (connection error/timeout)",
            "http_code": None
        }
