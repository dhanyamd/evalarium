"""Stream one public HTTP file onto disk."""

from __future__ import annotations

from typing import TYPE_CHECKING

import httpx


if TYPE_CHECKING:
    from pathlib import Path


class HttpDownloadError(RuntimeError):
    """A public HTTP file could not be written to disk."""


def stream_file(url: str, destination: Path, *, timeout: float) -> None:
    """Write the response body of ``url`` to ``destination``.

    Args:
      url: The public file to fetch.
      destination: The completed file path. A sibling ``.part`` file is used
        while the body is streaming.
      timeout: Seconds to wait for the HTTP client.

    Raises:
      HttpDownloadError: If the request fails or the destination cannot be
        written.

    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    try:
        with (
            httpx.Client(follow_redirects=True, timeout=timeout) as client,
            client.stream("GET", url) as response,
            partial.open("wb") as handle,
        ):
            response.raise_for_status()
            for chunk in response.iter_bytes():
                handle.write(chunk)
        partial.replace(destination)
    except (httpx.HTTPError, OSError) as error:
        partial.unlink(missing_ok=True)
        raise HttpDownloadError(f"download failed for {url}: {error}") from error


__all__ = ["HttpDownloadError", "stream_file"]
