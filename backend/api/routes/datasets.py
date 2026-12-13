"""Datasets and uploaded contexts (PLAN.md §4)."""

from __future__ import annotations

from fastapi import APIRouter, Body

from api.schemas import ContextDetail, DatasetSummary
from api.services import contexts

router = APIRouter(tags=["contexts"])


@router.get("/datasets", response_model=list[DatasetSummary])
def list_datasets() -> list[DatasetSummary]:
    """Every CSV in the data directory, with the size of its context."""
    summaries = []
    for dataset_id in contexts.dataset_ids():
        try:
            loaded = contexts.load_dataset(dataset_id)
        except Exception:
            continue  # a malformed file must not break the whole listing
        rows, columns = loaded.frame.shape
        summaries.append(
            DatasetSummary(
                id=dataset_id,
                name=loaded.name,
                file_name=f"{dataset_id}.csv",
                object_count=rows,
                attribute_count=columns,
                density=round(float(loaded.frame.to_numpy().mean()), 3),
            )
        )
    return summaries


@router.get("/datasets/{dataset_id}", response_model=ContextDetail)
def get_dataset(dataset_id: str) -> ContextDetail:
    """Labels plus the full 0/1 incidence table, for the cross-table view."""
    return _detail(contexts.load_dataset(dataset_id))


@router.post("/contexts", response_model=ContextDetail, status_code=201)
def upload_context(
    csv: str = Body(default="", media_type="text/plain", description="Raw CSV text"),
    name: str | None = None,
) -> ContextDetail:
    """Validate an uploaded cross-table and keep it in memory.

    Expected format, the same one every file in `data/` uses: the first column
    holds the object names, every other column is an attribute whose cells are
    0 or 1.
    """
    return _detail(contexts.store_upload(csv, name))


@router.get("/contexts/{upload_id}", response_model=ContextDetail)
def get_upload(upload_id: str) -> ContextDetail:
    return _detail(contexts.load_upload(upload_id))


def _detail(loaded: contexts.LoadedContext) -> ContextDetail:
    return ContextDetail(
        id=loaded.id,
        kind=loaded.kind,
        name=loaded.name,
        objects=loaded.objects,
        attributes=loaded.attributes,
        matrix=loaded.matrix,
    )
