"""The HTTP layer (PLAN.md C1)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import app, mount_frontend
from api.routes.trace import clear_caches
from api.services.contexts import clear_uploads
from helpers import DATA_DIR
from tracing.context_tools import DEFAULT_MAX_CONCEPTS, HARD_MAX_CONCEPTS
from tracing.schema import Trace

ROOT = Path(__file__).resolve().parents[2]
AIRLINES_CSV = (DATA_DIR / "fca_airlines.csv").read_text()


@pytest.fixture
def client():
    clear_uploads()
    clear_caches()
    with TestClient(app) as test_client:
        yield test_client
    clear_uploads()
    clear_caches()


def post_trace(client, **body):
    payload = {"context": {"kind": "dataset", "id": "fca_airlines"}} | body
    return client.post("/api/trace", json=payload)


def post_metrics(client, **body):
    payload = {"context": {"kind": "dataset", "id": "fca_airlines"}} | body
    return client.post("/api/metrics", json=payload)


# ----------------------------------------------------------------------- meta


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_limits_are_published_so_the_ui_need_not_hardcode_them(client):
    body = client.get("/api/limits").json()
    assert body["defaultMaxConcepts"] == DEFAULT_MAX_CONCEPTS
    assert body["hardMaxConcepts"] == HARD_MAX_CONCEPTS
    assert body["maxObjects"] > 0


# ------------------------------------------------------------------- datasets


def test_lists_every_shipped_dataset(client):
    body = client.get("/api/datasets").json()
    ids = {entry["id"] for entry in body}

    assert {"fca_airlines", "fca_benchmark_20x12", "fca_benchmark_100x50"} <= ids
    airlines = next(e for e in body if e["id"] == "fca_airlines")
    assert airlines["objectCount"] == 5
    assert airlines["attributeCount"] == 9
    assert airlines["name"] == "Airlines"
    assert 0 < airlines["density"] < 1


def test_dataset_detail_returns_the_cross_table(client):
    body = client.get("/api/datasets/fca_airlines").json()

    assert body["objects"][0] == "Air_Canada"
    assert body["attributes"][0] == "Latin_America"
    assert len(body["matrix"]) == 5
    assert all(len(row) == 9 for row in body["matrix"])
    assert set(v for row in body["matrix"] for v in row) <= {0, 1}


def test_unknown_dataset_is_404(client):
    response = client.get("/api/datasets/nope")
    assert response.status_code == 404
    assert "Unknown dataset" in response.json()["detail"]


@pytest.mark.parametrize("bad", ["../pyproject", "..%2Fpyproject", "../../etc/passwd"])
def test_dataset_ids_cannot_escape_the_data_directory(client, bad):
    """The guarantee is that no file outside `data/` is ever served.

    The status code deliberately is not asserted. Both the client and Starlette
    normalise `..` out of a path, so these never arrive at the datasets route at
    all -- they arrive as `/pyproject` or `/etc/passwd`, which, once the
    frontend has been built, are ordinary app routes that correctly answer with
    index.html. `test_load_dataset_refuses_traversal_directly` below pins the
    handler's own refusal, which is what actually does the work.
    """
    response = client.get(f"/api/datasets/{bad}")
    assert "[project]" not in response.text, "pyproject.toml leaked"
    assert "root:x:" not in response.text, "/etc/passwd leaked"
    assert not response.headers["content-type"].startswith("text/csv")


@pytest.mark.parametrize("bad", ["../pyproject", "subdir/file", "..\\windows"])
def test_load_dataset_refuses_traversal_directly(bad):
    from api.services.contexts import NotFound, load_dataset

    with pytest.raises(NotFound):
        load_dataset(bad)


# -------------------------------------------------------------------- uploads


def test_upload_round_trip(client):
    response = client.post("/api/contexts", content=AIRLINES_CSV)
    assert response.status_code == 201
    body = response.json()

    assert body["kind"] == "upload"
    assert len(body["objects"]) == 5
    assert client.get(f"/api/contexts/{body['id']}").json() == body

    # and it can immediately be traced
    traced = post_trace(client, context={"kind": "upload", "id": body["id"]})
    assert traced.status_code == 200
    assert traced.json()["meta"]["conceptCount"] == 6


def test_the_same_upload_twice_is_one_context(client):
    first = client.post("/api/contexts", content=AIRLINES_CSV).json()
    second = client.post("/api/contexts", content=AIRLINES_CSV).json()
    assert first["id"] == second["id"], "keyed by content hash"


@pytest.mark.parametrize(
    "csv, message",
    [
        ("name,a,b\ng1,1,1\ng2,1\n", "empty cells"),
        ("name,a,b\ng1,1,maybe\n", "Non-numeric"),
        ("name,a,a\ng1,1,1\n", "Duplicate attribute"),
        ("name,a\ng1,7\n", "0 or 1"),
        ("", "empty"),
    ],
)
def test_bad_upload_is_422_with_a_readable_reason(client, csv, message):
    response = client.post("/api/contexts", content=csv)
    assert response.status_code == 422
    assert message in response.json()["detail"]


def test_oversized_upload_is_rejected(client):
    response = client.post("/api/contexts", content="x" * 1_000_001)
    assert response.status_code == 422
    assert "larger than" in response.json()["detail"]


def test_missing_upload_tells_the_user_to_upload_again(client):
    response = client.get("/api/contexts/deadbeef")
    assert response.status_code == 404
    assert "upload the file again" in response.json()["detail"]


def test_tracing_an_evicted_upload_is_404(client):
    response = post_trace(client, context={"kind": "upload", "id": "deadbeef"})
    assert response.status_code == 404


# ------------------------------------------------------------------ algorithms


def test_lists_every_algorithm(client):
    body = client.get("/api/algorithms").json()

    assert [entry["id"] for entry in body] == [
        "next_closure",
        "close_by_one",
        "in_close",
        "lcm",
    ]
    for entry in body:
        assert entry["supportsDetailed"] is True
        assert len(entry["description"]) > 80, "the dropdown hint has to teach something"


# -------------------------------------------------------------------- metrics


def test_metrics_measures_every_algorithm(client):
    body = post_metrics(client).json()

    assert [row["algorithm"] for row in body["rows"]] == sorted(
        (row["algorithm"] for row in body["rows"]),
        key=lambda a: next(r["work"] for r in body["rows"] if r["algorithm"] == a),
    )
    assert {row["algorithm"] for row in body["rows"]} == {
        "next_closure",
        "close_by_one",
        "in_close",
        "lcm",
    }
    assert body["tooLarge"] is False
    assert body["objectCount"] == 5
    assert body["attributeCount"] == 9
    for row in body["rows"]:
        assert row["concepts"] == 6
        assert row["work"] > 0
        assert row["milliseconds"] > 0


def test_metrics_is_sorted_cheapest_first(client):
    rows = post_metrics(client).json()["rows"]
    assert [row["work"] for row in rows] == sorted(row["work"] for row in rows)


def test_metrics_honours_a_sub_context(client):
    whole = post_metrics(client).json()
    part = post_metrics(client, attributes=["Europe", "USA"]).json()

    assert part["attributeCount"] == 2
    assert part["rows"][0]["concepts"] < whole["rows"][0]["concepts"]


def test_metrics_refuses_a_context_it_cannot_benchmark(client):
    response = client.post(
        "/api/metrics",
        json={"context": {"kind": "dataset", "id": "fca_benchmark_100x50"}},
    )

    assert response.status_code == 200, "a refusal is an answer, not an error"
    body = response.json()
    assert body["tooLarge"] is True
    assert body["rows"] == []
    assert str(body["benchmarkCap"]) in body["detail"]


def test_metrics_ignores_min_support(client):
    """It filters concepts after enumeration, so it cannot change the work."""
    plain = post_metrics(client).json()
    filtered = post_metrics(client, minSupport=3).json()
    assert [row["work"] for row in plain["rows"]] == [
        row["work"] for row in filtered["rows"]
    ]


def test_metrics_rejects_an_unknown_dataset(client):
    response = client.post(
        "/api/metrics", json={"context": {"kind": "dataset", "id": "nope"}}
    )
    assert response.status_code == 404


# --------------------------------------------------------------------- traces


@pytest.mark.parametrize(
    "algorithm", ["next_closure", "close_by_one", "in_close", "lcm"]
)
@pytest.mark.parametrize("granularity", ["concept", "detailed"])
def test_trace_is_schema_valid_over_http(client, algorithm, granularity):
    body = post_trace(client, algorithm=algorithm, granularity=granularity).json()
    trace = Trace.model_validate(body)

    assert trace.meta.concept_count == 6
    assert trace.layout is not None
    assert body["steps"][0]["kind"] == "init"
    assert body["steps"][-1]["kind"] == "done"


def test_trace_json_is_camel_case(client):
    body = post_trace(client).json()
    assert "conceptCount" in body["meta"]
    assert "stepCount" in body["meta"]
    assert "concept_count" not in body["meta"]
    assert "addedEdges" in body["steps"][1]["focus"]


def test_concept_steps_carry_no_algo_block(client):
    body = post_trace(client).json()
    assert all("algo" not in step for step in body["steps"]), "excluded when null"


def test_unknown_algorithm_is_422_from_validation(client):
    response = post_trace(client, algorithm="bogus")
    assert response.status_code == 422


def test_sub_context_selection_shrinks_the_lattice(client):
    full = post_trace(client).json()
    sub = post_trace(client, attributes=["Europe", "USA", "Asia_Pacific"]).json()

    assert sub["meta"]["conceptCount"] < full["meta"]["conceptCount"]
    assert sub["meta"]["attributes"] == ["Europe", "Asia_Pacific", "USA"]
    assert "sub-context" in sub["steps"][0]["message"]


def test_unknown_attribute_in_a_selection_is_422(client):
    response = post_trace(client, attributes=["NotAnAttribute"])
    assert response.status_code == 422
    assert "Unknown attribute" in response.json()["detail"]


def test_min_support_produces_an_iceberg(client):
    body = post_trace(
        client,
        context={"kind": "dataset", "id": "fca_benchmark_20x12"},
        minSupport=6,
    ).json()

    assert body["meta"]["minSupport"] == 6
    assert body["meta"]["conceptCount"] < 88
    for step in body["steps"]:
        for op in step.get("ops", []):
            if op["op"] == "add_node":
                assert len(op["extent"]) >= 6


def test_truncation_is_reported_not_raised(client):
    body = post_trace(
        client, context={"kind": "dataset", "id": "fca_benchmark_100x50"}
    ).json()

    assert body["meta"]["truncated"] is True
    assert body["meta"]["conceptCount"] == DEFAULT_MAX_CONCEPTS
    assert "Stopped early" in body["steps"][-1]["message"]


def test_cache_returns_an_identical_body(client):
    first = post_trace(client, algorithm="in_close")
    second = post_trace(client, algorithm="in_close")
    assert first.json() == second.json()


def test_selection_order_does_not_defeat_the_cache(client):
    one = post_trace(client, attributes=["Europe", "USA"]).json()
    two = post_trace(client, attributes=["USA", "Europe"]).json()
    assert one == two


# ------------------------------------------------------------------- estimates


def test_estimate_is_exact_for_a_small_context(client):
    body = client.post(
        "/api/estimate", json={"context": {"kind": "dataset", "id": "fca_airlines"}}
    ).json()

    assert body == {
        "conceptCount": 6,
        "hitCap": False,
        "exact": True,
        "cap": HARD_MAX_CONCEPTS,
        "objectCount": 5,
        "attributeCount": 9,
        "withinDefaultLimit": True,
    }


def test_estimate_warns_before_an_explosion(client):
    body = client.post(
        "/api/estimate",
        json={"context": {"kind": "dataset", "id": "fca_benchmark_100x50"}},
    ).json()

    assert body["hitCap"] is True
    assert body["exact"] is False
    assert body["withinDefaultLimit"] is False


def test_estimate_reflects_the_selection(client):
    payload = {
        "context": {"kind": "dataset", "id": "fca_benchmark_100x50"},
        "attributes": [f"attr_{i:03d}" for i in range(6)],
    }
    body = client.post("/api/estimate", json=payload).json()

    assert body["attributeCount"] == 6
    assert body["exact"] is True
    assert body["withinDefaultLimit"] is True


def test_estimate_honours_min_support(client):
    base = {"context": {"kind": "dataset", "id": "fca_benchmark_20x12"}}
    full = client.post("/api/estimate", json=base).json()["conceptCount"]
    iceberg = client.post("/api/estimate", json=base | {"minSupport": 8}).json()
    assert 0 < iceberg["conceptCount"] < full


def test_negative_min_support_is_rejected(client):
    response = client.post(
        "/api/estimate",
        json={"context": {"kind": "dataset", "id": "fca_airlines"}, "minSupport": -1},
    )
    assert response.status_code == 422


# -------------------------------------------------------------------- openapi


def test_committed_openapi_is_current():
    sys.path.insert(0, str(ROOT / "backend" / "scripts"))
    from export_openapi import document

    path = ROOT / "docs" / "openapi.json"
    assert path.exists()
    assert path.read_text() == document(), (
        "docs/openapi.json is stale -- rerun backend/scripts/export_openapi.py "
        "(the frontend's TypeScript types are generated from it)"
    )


def test_openapi_describes_every_route():
    path = ROOT / "docs" / "openapi.json"
    paths = json.loads(path.read_text())["paths"]
    assert {"/api/trace", "/api/estimate", "/api/datasets", "/api/contexts"} <= set(paths)


# ------------------------------------------------------------ frontend mount


def test_frontend_mount_is_skipped_when_not_built(tmp_path):
    from fastapi import FastAPI

    assert mount_frontend(FastAPI(), tmp_path) is False


# --------------------------------------------------------------- static files


def _app_with_frontend(tmp_path):
    """A second app instance serving a stand-in `dist`, so the SPA fallback is
    exercised whether or not the real frontend has been built."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from api.main import NotFound, _not_found, mount_frontend
    from api.routes import datasets as datasets_route

    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>app</title>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP SECRET")

    app = FastAPI()
    app.include_router(datasets_route.router, prefix="/api")
    app.add_exception_handler(NotFound, _not_found)
    assert mount_frontend(app, dist) is True
    return TestClient(app), secret


def test_spa_serves_index_for_app_routes(tmp_path):
    client, _ = _app_with_frontend(tmp_path)

    for route in ["/", "/anything", "/deep/app/route"]:
        response = client.get(route)
        assert response.status_code == 200
        assert "<title>app</title>" in response.text


def test_spa_serves_real_files(tmp_path):
    client, _ = _app_with_frontend(tmp_path)

    response = client.get("/assets/app.js")
    assert response.status_code == 200
    assert "console.log(1)" in response.text


def test_spa_does_not_swallow_unknown_api_routes(tmp_path):
    """Without this the catch-all answers a misspelled endpoint with index.html
    and a 200, so the caller only finds out when the HTML fails to parse."""
    client, _ = _app_with_frontend(tmp_path)

    response = client.get("/api/no-such-endpoint")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")
    assert "<title>" not in response.text

    # A known route still works, and a known route's 404 is still its own.
    assert client.get("/api/datasets").status_code == 200
    assert client.get("/api/datasets/nope").status_code == 404


@pytest.mark.parametrize(
    "escape",
    [
        "/../secret.txt",
        "/..%2Fsecret.txt",
        "/%2e%2e/secret.txt",
        "/assets/../../secret.txt",
        "/a/b/../../../secret.txt",
    ],
)
def test_spa_cannot_serve_files_outside_dist(tmp_path, escape):
    client, secret = _app_with_frontend(tmp_path)

    response = client.get(escape)
    assert secret.read_text() not in response.text
