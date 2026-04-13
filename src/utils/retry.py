from __future__ import annotations

import time
import logging
from typing import Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


def retry_with_backoff(
    fn: Callable[[], T],
    max_retries: int = 3,
    backoff: float = 2.0,
    exceptions: tuple = (Exception,),
) -> T:
    """Execute fn with exponential backoff retries.

    Returns the result of fn on success.
    Raises the last exception if all retries are exhausted.
    """
    last_exception = None
    for attempt in range(1, max_retries + 1):
        try:
            return fn()
        except exceptions as e:
            last_exception = e
            if attempt < max_retries:
                wait = backoff ** attempt
                logger.warning(
                    f"Attempt {attempt}/{max_retries} failed: {e}. Retrying in {wait:.1f}s..."
                )
                time.sleep(wait)
            else:
                logger.error(f"All {max_retries} attempts failed. Last error: {e}")
    raise last_exception  # type: ignore
