"""
=============================================================================
 OpenFMR LMIS Sync Worker — Pydantic Models
=============================================================================
 This module defines the data-transfer objects used by the sync worker:

   • FHIRSyncPayload  — Accepts an incoming FHIR SupplyDelivery,
                         SupplyRequest, or InventoryReport resource pushed
                         from the Central Master LMIS.

   • SupplyConflictRecord — Schema for a row in the staging database's
                            `supply_conflicts` table, representing a data
                            conflict that requires manual review.
=============================================================================
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# =============================================================================
# 1. Incoming FHIR Resource Payload
# =============================================================================
class FHIRSyncPayload(BaseModel):
    """
    Generic payload model for an incoming FHIR supply chain resource.

    The sync endpoint accepts the raw FHIR JSON body — we model only
    the fields that are required for routing and conflict detection.
    The full resource body is forwarded as-is to the local HAPI FHIR
    server or stored verbatim in the staging database.

    Fields
    ------
    resourceType : str
        Must be ``"SupplyDelivery"``, ``"SupplyRequest"``, or
        ``"InventoryReport"``.
    id : str | None
        The logical FHIR resource ID (may be absent on first sync).
    identifier : list[dict]
        The array of FHIR Identifier objects.  At least one entry is
        expected to carry a primary tracking identifier such as a
        National Batch Number or Central Dispatch ID.
    """

    resourceType: str = Field(
        ...,
        description=(
            "FHIR resource type — must be 'SupplyDelivery', "
            "'SupplyRequest', or 'InventoryReport'."
        ),
    )
    id: Optional[str] = Field(
        default=None,
        description="Logical FHIR resource ID (may be absent for new resources).",
    )
    identifier: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Array of FHIR Identifier objects attached to the resource.",
    )

    # Allow pass-through of every other FHIR field (status, suppliedItem, …)
    model_config = {"extra": "allow"}


# =============================================================================
# 2. Staging Database — Supply Conflict Record
# =============================================================================
class SupplyConflictRecord(BaseModel):
    """
    Represents a single quarantined conflict in the ``supply_conflicts``
    staging table.

    When the sync worker detects that an incoming resource from the
    Central Master LMIS differs from a locally-modified version (e.g.,
    a clinic has marked a SupplyRequest as fulfilled or adjusted an
    InventoryReport count), it writes a record here so a Data Steward
    can compare both versions and decide which to keep.

    Fields
    ------
    conflict_id : str
        Unique UUID for this conflict record (auto-generated).
    resource_type : str
        One of ``"SupplyDelivery"``, ``"SupplyRequest"``, or
        ``"InventoryReport"``.
    identifier_system : str
        The ``system`` URI of the primary tracking identifier.
    identifier_value : str
        The ``value`` of the primary tracking identifier.
    status : str
        Current review status — one of ``"pending"``, ``"resolved"``,
        ``"rejected"``.
    local_state_json : dict
        Snapshot of the resource as it currently exists on the local
        HAPI FHIR server.
    incoming_state_json : dict
        Snapshot of the resource as received from the Central Master
        LMIS.
    created_at : datetime
        Timestamp when the conflict was first detected.
    """

    conflict_id: str = Field(
        default_factory=lambda: str(uuid.uuid4()),
        description="Unique UUID for the conflict record.",
    )
    resource_type: str = Field(
        ...,
        description=(
            "FHIR resource type (SupplyDelivery, SupplyRequest, "
            "or InventoryReport)."
        ),
    )
    identifier_system: str = Field(
        ...,
        description="The 'system' URI of the primary tracking identifier.",
    )
    identifier_value: str = Field(
        ...,
        description="The 'value' of the primary tracking identifier.",
    )
    status: str = Field(
        default="pending",
        description="Review status: pending | resolved | rejected.",
    )
    local_state_json: dict[str, Any] = Field(
        ...,
        description="Local resource state snapshot (JSON).",
    )
    incoming_state_json: dict[str, Any] = Field(
        ...,
        description="Incoming resource state snapshot (JSON).",
    )
    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the conflict was first detected.",
    )
