"""Example 002: Sub-dependency DAG resolution and per-request dependency caching.

Demonstrates:
- Composing a diamond-shaped dependency graph (A -> B, A -> C, B+C -> Endpoint).
- Proving FastAPI's default use_cache=True executes shared sub-dependencies ONCE per request.
- Proving use_cache=False forces fresh execution on every injection site in the same request.
"""

from typing import Annotated

from fastapi import Depends, FastAPI

app = FastAPI(title="Sub-Dependencies & Caching Demo")

CALL_COUNTERS: dict[str, int] = {"cached_token": 0, "fresh_nonce": 0}


def generate_request_token() -> str:
    """Shared root dependency cached per request by default (use_cache=True)."""
    CALL_COUNTERS["cached_token"] += 1
    return f"tok-{CALL_COUNTERS['cached_token']}"


def get_audit_context(
    token: Annotated[str, Depends(generate_request_token)],
) -> dict[str, str]:
    """Branch B depending on the shared request token."""
    return {"audit_token": token}


def get_billing_context(
    token: Annotated[str, Depends(generate_request_token)],
) -> dict[str, str]:
    """Branch C depending on the exact same shared request token."""
    return {"billing_token": token}


def generate_fresh_nonce() -> str:
    """Dependency intended to be evaluated freshly every time when use_cache=False."""
    CALL_COUNTERS["fresh_nonce"] += 1
    return f"nonce-{CALL_COUNTERS['fresh_nonce']}"


@app.get("/dag/cached")
def cached_dag_endpoint(
    audit: Annotated[dict[str, str], Depends(get_audit_context)],
    billing: Annotated[dict[str, str], Depends(get_billing_context)],
) -> dict[str, object]:
    """Both audit and billing share the single cached token generated for this request."""
    return {
        "audit": audit,
        "billing": billing,
        "token_calls_so_far": CALL_COUNTERS["cached_token"],
    }


@app.get("/dag/uncached")
def uncached_endpoint(
    first_nonce: Annotated[str, Depends(generate_fresh_nonce, use_cache=False)],
    second_nonce: Annotated[str, Depends(generate_fresh_nonce, use_cache=False)],
) -> dict[str, object]:
    """Setting use_cache=False evaluates generate_fresh_nonce twice in a single request."""
    return {
        "first_nonce": first_nonce,
        "second_nonce": second_nonce,
        "nonce_calls_so_far": CALL_COUNTERS["fresh_nonce"],
    }


def run_self_tests() -> None:
    """Verify diamond DAG caching (1 call) vs use_cache=False (2 calls)."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    CALL_COUNTERS["cached_token"] = 0
    CALL_COUNTERS["fresh_nonce"] = 0

    cached_resp = client.get("/dag/cached")
    assert cached_resp.status_code == 200
    cached_data = cached_resp.json()
    assert cached_data["audit"]["audit_token"] == "tok-1"
    assert cached_data["billing"]["billing_token"] == "tok-1"
    assert cached_data["token_calls_so_far"] == 1
    print("GET /dag/cached (1st request) ->", cached_resp.status_code, cached_data)

    # A second HTTP request gets a brand-new per-request cache (tok-2)
    cached_resp_2 = client.get("/dag/cached")
    assert cached_resp_2.json()["token_calls_so_far"] == 2
    assert cached_resp_2.json()["audit"]["audit_token"] == "tok-2"
    print("GET /dag/cached (2nd request) ->", cached_resp_2.status_code, cached_resp_2.json())

    uncached_resp = client.get("/dag/uncached")
    assert uncached_resp.status_code == 200
    uncached_data = uncached_resp.json()
    assert uncached_data["first_nonce"] == "nonce-1"
    assert uncached_data["second_nonce"] == "nonce-2"
    assert uncached_data["nonce_calls_so_far"] == 2
    print("GET /dag/uncached ->", uncached_resp.status_code, uncached_data)

    print("All Chapter 006 Example 002 checks passed.")


if __name__ == "__main__":
    run_self_tests()
