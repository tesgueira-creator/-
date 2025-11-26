"""
XENODATA SSL Solutions Module
=============================
Comprehensive SSL/TLS error handling and certificate management.
"""

import ssl
import socket
import logging
import urllib3
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple
from pathlib import Path
import certifi
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)

# Disable SSL warnings for insecure requests (when explicitly allowed)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# =============================================================================
# SSL Error Types and Solutions
# =============================================================================

SSL_ERROR_SOLUTIONS = {
    "CERTIFICATE_VERIFY_FAILED": {
        "description": "SSL certificate verification failed",
        "causes": [
            "Self-signed certificate",
            "Expired certificate",
            "Certificate chain incomplete",
            "System CA bundle outdated",
        ],
        "solutions": [
            "Update certifi: pip install --upgrade certifi",
            "Use verify=False for trusted sites (not recommended for production)",
            "Add custom CA certificate to trust store",
            "Update system certificates",
        ],
        "auto_fix": "retry_with_verify_false",
    },
    "SSL_HANDSHAKE_FAILURE": {
        "description": "TLS/SSL handshake failed",
        "causes": [
            "TLS version mismatch",
            "Cipher suite incompatibility",
            "Server configuration issues",
        ],
        "solutions": [
            "Try different TLS version",
            "Update SSL library",
            "Check server SSL configuration",
        ],
        "auto_fix": "retry_with_legacy_ssl",
    },
    "TLSV1_ALERT_PROTOCOL_VERSION": {
        "description": "TLS protocol version not supported",
        "causes": [
            "Server requires newer/older TLS version",
            "Client TLS version too old/new",
        ],
        "solutions": ["Use TLS 1.2 or higher", "Update SSL/TLS libraries"],
        "auto_fix": "retry_with_tls12",
    },
    "CONNECTION_RESET": {
        "description": "Connection reset by peer",
        "causes": ["Firewall blocking", "Server overload", "Rate limiting"],
        "solutions": [
            "Add delay between requests",
            "Use different IP/proxy",
            "Check if site is accessible",
        ],
        "auto_fix": "retry_with_delay",
    },
    "TIMEOUT": {
        "description": "Connection or read timeout",
        "causes": ["Slow server response", "Network issues", "Server overload"],
        "solutions": [
            "Increase timeout values",
            "Check network connectivity",
            "Try at different time",
        ],
        "auto_fix": "retry_with_longer_timeout",
    },
}


# =============================================================================
# SSL Context Builders
# =============================================================================


def create_default_ssl_context() -> ssl.SSLContext:
    """Create a standard SSL context with secure defaults."""
    ctx = ssl.create_default_context(cafile=certifi.where())
    ctx.check_hostname = True
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def create_legacy_ssl_context() -> ssl.SSLContext:
    """Create SSL context for legacy servers with relaxed security."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.set_ciphers("DEFAULT:@SECLEVEL=1")
    return ctx


def create_permissive_ssl_context() -> ssl.SSLContext:
    """Create most permissive SSL context (use with caution)."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.options |= ssl.OP_LEGACY_SERVER_CONNECT
    return ctx


# =============================================================================
# SSL-Aware HTTP Adapter
# =============================================================================


class SSLAdapter(HTTPAdapter):
    """HTTP adapter with custom SSL handling and retry logic."""

    def __init__(
        self,
        ssl_context: Optional[ssl.SSLContext] = None,
        max_retries: int = 3,
        backoff_factor: float = 0.5,
        **kwargs,
    ):
        self.ssl_context = ssl_context or create_default_ssl_context()

        retry_strategy = Retry(
            total=max_retries,
            backoff_factor=backoff_factor,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "OPTIONS", "POST"],
        )

        super().__init__(max_retries=retry_strategy, **kwargs)

    def init_poolmanager(self, *args, **kwargs):
        kwargs["ssl_context"] = self.ssl_context
        return super().init_poolmanager(*args, **kwargs)


# =============================================================================
# SSL-Safe Session Factory
# =============================================================================


class SSLSafeSession:
    """Session factory with automatic SSL error recovery."""

    def __init__(self, verify_ssl: bool = True, allow_fallback: bool = True):
        self.verify_ssl = verify_ssl
        self.allow_fallback = allow_fallback
        self.ssl_issues: List[Dict[str, Any]] = []
        self._session = None

    def get_session(self, use_legacy: bool = False) -> requests.Session:
        """Get a configured requests session."""
        session = requests.Session()

        if use_legacy:
            adapter = SSLAdapter(ssl_context=create_legacy_ssl_context())
        else:
            adapter = SSLAdapter()

        session.mount("https://", adapter)
        session.mount("http://", HTTPAdapter(max_retries=3))

        return session

    def request(
        self, method: str, url: str, **kwargs
    ) -> Tuple[Optional[requests.Response], Optional[Dict[str, Any]]]:
        """Make request with automatic SSL error handling."""

        error_info = None
        attempts = [
            {"verify": self.verify_ssl, "desc": "Standard SSL"},
            {"verify": False, "desc": "Disabled verification"},
            {"legacy": True, "verify": False, "desc": "Legacy SSL context"},
        ]

        for attempt in attempts:
            try:
                session = self.get_session(use_legacy=attempt.get("legacy", False))
                response = session.request(
                    method,
                    url,
                    verify=attempt.get("verify", True),
                    timeout=kwargs.pop("timeout", 30),
                    **kwargs,
                )
                return response, None

            except requests.exceptions.SSLError as e:
                error_str = str(e)
                error_type = self._classify_ssl_error(error_str)
                error_info = {
                    "url": url,
                    "error_type": error_type,
                    "error_message": error_str,
                    "attempt": attempt["desc"],
                    "timestamp": datetime.utcnow().isoformat(),
                }
                self.ssl_issues.append(error_info)

                if not self.allow_fallback:
                    break

                logger.warning(f"SSL error on {url} ({attempt['desc']}): {error_type}")
                continue

            except requests.exceptions.RequestException as e:
                error_info = {
                    "url": url,
                    "error_type": "REQUEST_ERROR",
                    "error_message": str(e),
                    "timestamp": datetime.utcnow().isoformat(),
                }
                break

        return None, error_info

    def _classify_ssl_error(self, error_str: str) -> str:
        """Classify SSL error type."""
        error_str = error_str.upper()

        if "CERTIFICATE_VERIFY_FAILED" in error_str:
            return "CERTIFICATE_VERIFY_FAILED"
        elif "HANDSHAKE" in error_str:
            return "SSL_HANDSHAKE_FAILURE"
        elif "PROTOCOL_VERSION" in error_str or "TLSV1" in error_str:
            return "TLSV1_ALERT_PROTOCOL_VERSION"
        elif "RESET" in error_str:
            return "CONNECTION_RESET"
        elif "TIMEOUT" in error_str:
            return "TIMEOUT"
        else:
            return "UNKNOWN_SSL_ERROR"

    def get_issues_report(self) -> Dict[str, Any]:
        """Get report of SSL issues encountered."""
        by_type = {}
        for issue in self.ssl_issues:
            err_type = issue["error_type"]
            if err_type not in by_type:
                by_type[err_type] = {
                    "count": 0,
                    "urls": [],
                    "solution": SSL_ERROR_SOLUTIONS.get(err_type, {}),
                }
            by_type[err_type]["count"] += 1
            by_type[err_type]["urls"].append(issue["url"])

        return {
            "total_issues": len(self.ssl_issues),
            "by_type": by_type,
            "issues": self.ssl_issues,
        }


# =============================================================================
# Certificate Checker
# =============================================================================


def check_ssl_certificate(hostname: str, port: int = 443) -> Dict[str, Any]:
    """Check SSL certificate for a hostname."""
    result = {
        "hostname": hostname,
        "port": port,
        "valid": False,
        "expires": None,
        "issuer": None,
        "subject": None,
        "errors": [],
    }

    try:
        context = ssl.create_default_context()
        with socket.create_connection((hostname, port), timeout=10) as sock:
            with context.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()

                result["valid"] = True
                result["subject"] = dict(x[0] for x in cert.get("subject", []))
                result["issuer"] = dict(x[0] for x in cert.get("issuer", []))

                # Parse expiry
                not_after = cert.get("notAfter")
                if not_after:
                    # Format: 'Mon DD HH:MM:SS YYYY GMT'
                    expiry = datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z")
                    result["expires"] = expiry.isoformat()
                    result["days_until_expiry"] = (expiry - datetime.utcnow()).days
                    result["expired"] = expiry < datetime.utcnow()

    except ssl.SSLCertVerificationError as e:
        result["errors"].append(f"Certificate verification failed: {e}")
    except ssl.SSLError as e:
        result["errors"].append(f"SSL error: {e}")
    except socket.error as e:
        result["errors"].append(f"Connection error: {e}")
    except Exception as e:
        result["errors"].append(f"Unknown error: {e}")

    return result


def check_multiple_hosts(hosts: List[str]) -> List[Dict[str, Any]]:
    """Check SSL certificates for multiple hosts."""
    results = []
    for host in hosts:
        # Extract hostname from URL if needed
        if "://" in host:
            from urllib.parse import urlparse

            host = urlparse(host).netloc

        result = check_ssl_certificate(host)
        results.append(result)

    return results


# =============================================================================
# SSL Health Report
# =============================================================================


def generate_ssl_health_report(sources: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Generate SSL health report for all configured sources."""

    hosts = []
    for source in sources:
        url = source.get("list_url", "")
        if url:
            from urllib.parse import urlparse

            parsed = urlparse(url)
            if parsed.netloc:
                hosts.append(parsed.netloc)

    # Deduplicate
    hosts = list(set(hosts))

    cert_results = check_multiple_hosts(hosts)

    valid_count = sum(1 for r in cert_results if r["valid"])
    expiring_soon = [r for r in cert_results if r.get("days_until_expiry", 999) < 30]
    expired = [r for r in cert_results if r.get("expired", False)]
    failed = [r for r in cert_results if not r["valid"]]

    return {
        "timestamp": datetime.utcnow().isoformat(),
        "total_hosts": len(hosts),
        "valid_certificates": valid_count,
        "expiring_soon": len(expiring_soon),
        "expired": len(expired),
        "verification_failed": len(failed),
        "details": cert_results,
        "expiring_soon_details": expiring_soon,
        "failed_details": failed,
        "recommendations": _generate_ssl_recommendations(cert_results),
    }


def _generate_ssl_recommendations(results: List[Dict[str, Any]]) -> List[str]:
    """Generate recommendations based on SSL check results."""
    recommendations = []

    expired = [r for r in results if r.get("expired", False)]
    if expired:
        recommendations.append(
            f"⚠️ {len(expired)} hosts have expired certificates. "
            "Use verify_ssl: false for these sources."
        )

    expiring = [r for r in results if 0 < r.get("days_until_expiry", 999) < 30]
    if expiring:
        recommendations.append(
            f"⏰ {len(expiring)} certificates expiring within 30 days. "
            "Monitor these hosts."
        )

    failed = [r for r in results if not r["valid"]]
    if failed:
        for f in failed:
            if f["errors"]:
                recommendations.append(f"❌ {f['hostname']}: {f['errors'][0][:100]}")

    if not recommendations:
        recommendations.append("✅ All SSL certificates are valid and up to date.")

    return recommendations


# =============================================================================
# SSL Solution Manager (for Web Interface)
# =============================================================================


class SSLSolutionManager:
    """Manages SSL configurations and bypass settings."""

    _bypassed_domains: set = set()

    def __init__(self):
        pass

    def is_bypassed(self, domain: str) -> bool:
        """Check if domain has SSL bypass enabled."""
        return domain in self._bypassed_domains

    def add_bypass(self, domain: str):
        """Add domain to bypass list."""
        self._bypassed_domains.add(domain)
        logger.warning(f"SSL bypass enabled for: {domain}")

    def remove_bypass(self, domain: str):
        """Remove domain from bypass list."""
        self._bypassed_domains.discard(domain)
        logger.info(f"SSL verification enabled for: {domain}")

    def get_bypassed_domains(self) -> List[str]:
        """Get list of bypassed domains."""
        return list(self._bypassed_domains)

    def diagnose_ssl(self, url: str) -> Dict[str, Any]:
        """Diagnose SSL issues for a URL."""
        from urllib.parse import urlparse

        parsed = urlparse(url)
        domain = parsed.netloc

        result = {
            "url": url,
            "domain": domain,
            "status": "unknown",
            "message": "",
            "certificate": None,
            "solutions": [],
        }

        try:
            cert_info = check_ssl_certificate(domain)
            result["certificate"] = cert_info

            if cert_info["valid"]:
                if cert_info.get("days_until_expiry", 999) < 30:
                    result["status"] = "expiring"
                    result["message"] = (
                        f"Certificate expires in {cert_info['days_until_expiry']} days"
                    )
                    result["solutions"].append("Monitor certificate renewal")
                else:
                    result["status"] = "valid"
                    result["message"] = "SSL certificate is valid"
            else:
                result["status"] = "error"
                result["message"] = (
                    cert_info["errors"][0] if cert_info["errors"] else "Unknown error"
                )
                result["solutions"] = SSL_ERROR_SOLUTIONS.get(
                    "CERTIFICATE_VERIFY_FAILED", {}
                ).get("solutions", [])

        except Exception as e:
            result["status"] = "error"
            result["message"] = str(e)

        return result


# =============================================================================
# Quick Fix Functions
# =============================================================================


def quick_fix_request(url: str, **kwargs) -> requests.Response:
    """Make a request with automatic SSL error handling."""
    safe_session = SSLSafeSession(verify_ssl=True, allow_fallback=True)
    response, error = safe_session.request("GET", url, **kwargs)

    if response is None:
        raise requests.exceptions.RequestException(f"Failed to fetch {url}: {error}")

    return response


def test_url_ssl(url: str) -> Dict[str, Any]:
    """Test URL accessibility and SSL status."""
    from urllib.parse import urlparse

    parsed = urlparse(url)

    cert_info = (
        check_ssl_certificate(parsed.netloc) if parsed.scheme == "https" else None
    )

    result = {
        "url": url,
        "ssl_check": cert_info,
        "accessible": False,
        "response_time_ms": None,
        "status_code": None,
        "error": None,
    }

    import time

    start = time.time()

    try:
        response = quick_fix_request(url, timeout=15)
        result["accessible"] = True
        result["status_code"] = response.status_code
        result["response_time_ms"] = int((time.time() - start) * 1000)
    except Exception as e:
        result["error"] = str(e)

    return result


# =============================================================================
# CLI Interface
# =============================================================================

if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description="SSL Solutions Tool")
    parser.add_argument("--check", "-c", help="Check SSL certificate for host")
    parser.add_argument("--test", "-t", help="Test URL accessibility")
    parser.add_argument(
        "--report", "-r", action="store_true", help="Generate full SSL report"
    )
    parser.add_argument("--sources", "-s", help="Path to sources.json")

    args = parser.parse_args()

    if args.check:
        result = check_ssl_certificate(args.check)
        print(json.dumps(result, indent=2))

    elif args.test:
        result = test_url_ssl(args.test)
        print(json.dumps(result, indent=2))

    elif args.report:
        sources_path = args.sources or "sources.json"
        with open(sources_path) as f:
            sources = json.load(f)
        report = generate_ssl_health_report(sources)
        print(json.dumps(report, indent=2))

    else:
        parser.print_help()
