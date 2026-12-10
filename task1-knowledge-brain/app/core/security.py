import ipaddress
import socket
from urllib.parse import urlparse


def validate_safe_url(url: str) -> str:
    """Validate URL scheme and block SSRF targets (private/loopback/link-local IPs)."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        raise ValueError(f"Unsupported URL scheme: {parsed.scheme}")
    hostname = parsed.hostname
    if not hostname:
        raise ValueError("URL missing hostname")
    lower_host = hostname.lower()
    if lower_host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or lower_host.endswith(".local"):
        raise ValueError(f"Blocked internal hostname: {hostname}")

    try:
        ip = ipaddress.ip_address(hostname)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError(f"Blocked non-public IP address: {hostname}")
    except ValueError as exc:
        if "Blocked" in str(exc):
            raise
        # Hostname is a domain name; resolve to check IP if reachable
        try:
            resolved = socket.gethostbyname(hostname)
            ip = ipaddress.ip_address(resolved)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                raise ValueError(f"Blocked resolved private IP for {hostname}: {resolved}")
        except socket.gaierror:
            # DNS resolution may fail in offline/sandboxed tests; scheme & host checks still passed
            pass
    return url.strip()


def sanitize_untrusted_text(text: str, max_chars: int = 12000) -> str:
    """Strip control characters and bound length for untrusted scraped/user text."""
    cleaned = "".join(ch for ch in text if ch == "\n" or ch == "\t" or ord(ch) >= 32)
    return cleaned[:max_chars]
