import asyncio
import socket
import zlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from http.cookiejar import CookieJar, DefaultCookiePolicy
from ipaddress import ip_address
from urllib.parse import urljoin

import httpx

from .registry import SourceSpec
from .rss import MAX_BYTES, FeedError, safe_url

REDIRECTS = {301, 302, 303, 307, 308}
Resolver = Callable[[str], Awaitable[list[str]]]


async def resolve_dns(host: str) -> list[str]:
    loop = asyncio.get_running_loop()
    records = await loop.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(record[4][0] for record in records))


def retry_seconds(value: str | None) -> int:
    if not value or len(value) > 100:
        return 0
    try:
        if value.isascii() and value.isdigit():
            seconds = int(value)
        else:
            seconds = int(
                (parsedate_to_datetime(value).astimezone(UTC) - datetime.now(UTC)).total_seconds()
            )
        return max(0, min(seconds, 7 * 86400))
    except (ValueError, OverflowError, TypeError):
        return 0


def network_client() -> httpx.AsyncClient:
    # The request URL is pinned to an IP. A fresh connection avoids sharing TLS
    # sessions across different Host/SNI names that use a common CDN IP.
    return httpx.AsyncClient(
        timeout=httpx.Timeout(8.0, connect=5.0),
        trust_env=False,
        limits=httpx.Limits(max_connections=4, max_keepalive_connections=0),
        follow_redirects=False,
        # The connection URL is an IP, not a publisher's cookie origin. Never store cookies.
        cookies=CookieJar(policy=DefaultCookiePolicy(allowed_domains=())),
        headers={
            "User-Agent": "ShrutiLocal/0.1 (public RSS reader)",
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9, */*;q=0.1",
            "Accept-Encoding": "gzip, identity",
        },
    )


@dataclass(frozen=True)
class Result:
    body: bytes | None
    etag: str | None
    last_modified: str | None


def useful_header(headers, key):
    value = headers.get(key)
    return (
        value
        if value and len(value) <= 512 and value.isascii() and all(31 < ord(c) < 127 for c in value)
        else None
    )


async def read_bounded(response):
    declared = response.headers.get("Content-Length", "")
    if declared and (
        not declared.isascii()
        or not declared.isdigit()
        or len(declared) > 10
        or int(declared) > MAX_BYTES
    ):
        raise FeedError("Feed response exceeds size limit")
    mime = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
    if mime in {"text/html", "application/xhtml+xml", "application/json"}:
        raise FeedError(
            "Publisher sent a non-feed response",
            cooldown_seconds=86400 if mime.endswith("html") or mime.endswith("xhtml+xml") else 0,
        )
    coding = response.headers.get("Content-Encoding", "identity").lower().strip()
    if coding not in {"", "identity", "gzip"}:
        raise FeedError("Unsupported feed response encoding")
    data = bytearray()
    async for chunk in response.aiter_raw():
        if len(data) + len(chunk) > MAX_BYTES:
            raise FeedError("Feed response exceeds size limit")
        data.extend(chunk)
    if coding == "gzip":
        try:
            decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
            result = decoder.decompress(data, MAX_BYTES + 1)
            if len(result) > MAX_BYTES or not decoder.eof or decoder.unused_data:
                raise FeedError("Invalid or oversized gzip feed")
            return result
        except zlib.error as exc:
            raise FeedError("Invalid gzip feed") from exc
    return bytes(data)


async def fetch_feed(
    client: httpx.AsyncClient,
    spec: SourceSpec,
    *,
    etag: str | None = None,
    modified: str | None = None,
    resolver: Resolver = resolve_dns,
) -> Result:
    if not spec.enabled or spec.verification.status != "verified" or not spec.feed_url:
        raise FeedError("Only verified registry feeds may be fetched")
    target = spec.feed_url
    headers = {}
    if etag:
        headers["If-None-Match"] = etag
    if modified:
        headers["If-Modified-Since"] = modified
    try:
        # Includes DNS, redirects and stream read; a slow drip cannot hold a slot forever.
        async with asyncio.timeout(18):
            for attempt in range(3):
                validated = safe_url(target, spec.allowed_feed_hosts)
                if validated is None or validated.hostname is None:
                    raise FeedError("Feed or redirect target is not allowed")
                host = validated.hostname
                # Registry feed hosts must be DNS names, never literal addresses.
                try:
                    ip_address(host)
                except ValueError:
                    pass
                else:
                    raise FeedError("Feed host must be a publisher DNS name")
                ips = [ip_address(raw) for raw in await resolver(host)]
                if not ips or any(
                    not ip.is_global
                    or ip.is_multicast
                    or ip.is_reserved
                    or (ip.version == 6 and ip.ipv4_mapped is not None)
                    for ip in ips
                ):
                    raise FeedError("Publisher DNS returned a non-public address")
                ip = min(ips, key=lambda item: item.version)
                pinned = httpx.URL(validated._replace(fragment="").geturl()).copy_with(host=str(ip))
                request = client.build_request(
                    "GET",
                    pinned,
                    headers={**headers, "Host": host},
                    extensions={"sni_hostname": host},
                )
                # Strip cookies after merging client defaults, independently for every hop.
                request.headers.pop("Cookie", None)
                response = await client.send(request, stream=True, auth=None, follow_redirects=False)
                try:
                    code = response.status_code
                    if code in REDIRECTS:
                        location = response.headers.get("Location")
                        if not location or attempt == 2:
                            raise FeedError("Invalid or excessive feed redirect")
                        target = urljoin(target, location)
                        continue
                    new_etag = useful_header(response.headers, "etag")
                    last_modified = useful_header(response.headers, "last-modified")
                    if code == 304:
                        if not headers:
                            raise FeedError("Unexpected unmodified response")
                        return Result(None, new_etag or etag, last_modified or modified)
                    if code != 200:
                        cooldown = retry_seconds(response.headers.get("Retry-After"))
                        if code == 429:
                            cooldown = max(cooldown, 3600)
                        elif code in {401, 403, 407, 451}:
                            cooldown = max(cooldown, 86400)
                        raise FeedError(
                            f"Publisher returned HTTP {code}",
                            retryable=not cooldown and code in {500, 502, 503, 504},
                            cooldown_seconds=cooldown,
                        )
                    return Result(await read_bounded(response), new_etag, last_modified)
                finally:
                    await response.aclose()
    except (TimeoutError, OSError, httpx.RequestError) as exc:
        raise FeedError("Feed network request failed or timed out", retryable=True) from exc
    except (ValueError, httpx.InvalidURL) as exc:
        raise FeedError("Invalid feed connection target") from exc
    raise FeedError("Feed redirect limit reached")
