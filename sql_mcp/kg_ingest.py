"""Medulla ingestion for reflected relational schemas.

Writes use ``scion_sdk.ingest`` -- the generated ``SourceIngest`` client,
not a local ingestion helper. Nodes use canonical ``node_type`` and edges use
canonical ``relationship``; nodes and edges commit in one transaction. Missing
engine dependencies, rejected records, conflicts, and transaction failures
propagate as ``IngestError``.
"""

from __future__ import annotations

import hashlib
import json
import logging
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from scion_sdk.ingest import (
    ChangeSet,
    ContractSource,
    Entity,
    IngestError,
    KnowledgeIngest,
    Relationship,
    current_ingest,
)
from scion_sdk.ingest.sql_profile import ProfileRefusal, build_column_profile
from scion_sdk.links import (
    HAS_LINK_KEY,
    LINK_KEY_NODE_TYPE,
    LinkContractError,
    get_contract,
    key_node_id,
    normalize_key,
)

#: Sampled values for the column profiles: table name -> column name -> values.
ColumnSamples = Mapping[str, Mapping[str, Sequence[object]]]

#: The local declaration the engine must have accepted: the connector's mappings.
_DECLARATION = Path(__file__).parent / "ontology" / "mappings" / "source.yaml"

#: The contract every binding of this connector runs under; its digest is the
#: SHA-256 of the shipped mapping declaration.
CONTRACT = ContractSource(digest=hashlib.sha256(_DECLARATION.read_bytes()).hexdigest())

_BINDING = CONTRACT.bind("sql-mcp", "database")
_MAX_OBJECTS = 5_000
_RELATIONSHIPS_PER_OBJECT = 4

_ENTITY_RESERVED_KEYS = frozenset({"id", "node_type"})
_RELATIONSHIP_RESERVED_KEYS = frozenset({"source", "target", "relationship"})


def _flat_property(value: Any) -> Any:
    """A nested value as canonical JSON text.

    The ingest request builder refuses a nested dictionary the connector
    mapping does not declare, so the column profile travels as one JSON string.
    The persistence privacy guard redacts a bare run of ten digits as a phone
    number, so the 32-bit fixed-point distinct ratio is written as the exact
    float ``distinct_ratio`` (``distinct_ratio_q32 / 2**32``).
    """
    if not isinstance(value, Mapping):
        return value
    flat = dict(value)
    if "distinct_ratio_q32" in flat:
        flat["distinct_ratio"] = flat.pop("distinct_ratio_q32") / (1 << 32)
    return json.dumps(flat, sort_keys=True, separators=(",", ":"))


def _to_entity(record: dict[str, Any]) -> Entity:
    return Entity(
        id=record.get("id"),
        node_type=record.get("node_type"),
        properties={
            key: _flat_property(value)
            for key, value in record.items()
            if key not in _ENTITY_RESERVED_KEYS
        },
    )


def _to_relationship(record: dict[str, Any]) -> Relationship:
    properties = {
        key: value
        for key, value in record.items()
        if key not in _RELATIONSHIP_RESERVED_KEYS
    }
    return Relationship(
        source=record["source"],
        target=record["target"],
        relationship=record["relationship"],
        properties=properties or None,
    )


async def ingest_entities(
    entities: list[dict[str, Any]],
    relationships: list[dict[str, Any]] | None = None,
    *,
    ingest: KnowledgeIngest | None = None,
) -> dict[str, int]:
    """Write canonical typed nodes and relationships in one transaction."""
    if not entities:
        raise IngestError("ingest_entities needs at least one entity")
    change_set = ChangeSet(
        entities=tuple(_to_entity(entity) for entity in entities),
        relationships=tuple(
            _to_relationship(relationship) for relationship in relationships or ()
        ),
    )
    service = ingest or current_ingest()
    receipt = await service.submit(_BINDING, change_set)
    return {"nodes": receipt.affected_count, "edges": receipt.relationship_count}


# ---------------------------------------------------------------------------- #
# Mappers — reflected relational schema -> typed entity/relationship dicts
# ---------------------------------------------------------------------------- #


logger = logging.getLogger("sql_mcp.kg")

#: The joins a table anchors: code that reads it and change streams that track it.
TABLE_CONTRACTS = ("code-data-link", "cdc-table-link")


def _schema_label(schema: str | None) -> str:
    return schema or "default"


class _CatalogIngestState:
    """Accumulates entities/relationships while mapping one schema catalog,
    enforcing the bounded max_objects/max_relationships caps.
    """

    def __init__(
        self,
        connection: str,
        label: str,
        schema_id: str,
        max_objects: int,
        samples: ColumnSamples | None = None,
    ) -> None:
        self.samples = samples
        self.connection = connection
        self.label = label
        self.schema_id = schema_id
        self.max_objects = max_objects
        self.max_relationships = max_objects * _RELATIONSHIPS_PER_OBJECT
        self.entities: list[dict[str, Any]] = []
        self.relationships: list[dict[str, Any]] = []
        self.link_entities: dict[str, dict[str, Any]] = {}
        self.refused: list[str] = []

    def entities_full(self) -> bool:
        return len(self.entities) >= self.max_objects

    def add_entity(self, entity: dict[str, Any]) -> None:
        self.entities.append(entity)

    def add_relationship(self, source: str, target: str, relationship: str) -> None:
        if len(self.relationships) < self.max_relationships:
            self.relationships.append(
                {
                    "source": source,
                    "target": target,
                    "relationship": relationship,
                }
            )


def _validate_max_objects(max_objects: int) -> None:
    if (
        isinstance(max_objects, bool)
        or not isinstance(max_objects, int)
        or not 1 <= max_objects <= _MAX_OBJECTS
    ):
        raise ValueError(f"max_objects must be between 1 and {_MAX_OBJECTS}.")


def _validate_catalog_shape(catalog: dict[str, Any]) -> None:
    if not isinstance(catalog, dict) or not isinstance(catalog.get("objects"), list):
        raise ValueError("catalog must be a bounded SQL schema catalog object.")


def _add_view_entity(state: _CatalogIngestState, name: str) -> None:
    view_id = f"database:view:{state.connection}.{state.label}.{name}"
    state.add_entity(
        {
            "id": view_id,
            "node_type": "DatabaseView",
            "name": name,
            "schema": state.label,
            "connection": state.connection,
            "externalToolId": f"{state.connection}.{state.label}.{name}",
        }
    )
    state.add_relationship(state.schema_id, view_id, "hasView")


def _add_table_entity(state: _CatalogIngestState, name: str) -> str:
    table_id = f"database:table:{state.connection}.{state.label}.{name}"
    state.add_entity(
        {
            "id": table_id,
            "node_type": "DatabaseTable",
            "name": name,
            "schema": state.label,
            "connection": state.connection,
            "externalToolId": f"{state.connection}.{state.label}.{name}",
        }
    )
    state.add_relationship(state.schema_id, table_id, "hasTable")
    return table_id


def _add_foreign_key_relationships(
    state: _CatalogIngestState, table_id: str, foreign_keys: list
) -> set[str]:
    foreign_key_columns: set[str] = set()
    for foreign_key in foreign_keys:
        if not isinstance(foreign_key, dict):
            continue
        foreign_key_columns.update(foreign_key.get("columns") or [])
        referred = foreign_key.get("referred_table")
        if isinstance(referred, str) and referred:
            target = f"database:table:{state.connection}.{state.label}.{referred}"
            state.add_relationship(table_id, target, "referencesTable")
    return foreign_key_columns


def _column_profile(
    state: _CatalogIngestState,
    table_name: str,
    column: dict,
    column_name: str,
    is_foreign_key: bool,
) -> dict[str, Any] | None:
    """The SDK column profile of one column, as entity property data.

    A table without a sample (``samples`` absent or the table missing from it)
    and a column without a declared type get no profile.
    """
    if state.samples is None or table_name not in state.samples:
        return None
    try:
        profile = build_column_profile(
            data_type=column.get("type") and str(column.get("type")),
            is_foreign_key=is_foreign_key,
            values=state.samples[table_name].get(column_name, ()),
        )
    except ProfileRefusal:
        return None
    return profile.model_dump(mode="json")


def _add_column_entities(
    state: _CatalogIngestState,
    table_id: str,
    table_name: str,
    columns: list,
    foreign_key_columns: set[str],
) -> None:
    for column in columns:
        if state.entities_full() or not isinstance(column, dict):
            break
        column_name = column.get("name")
        if not isinstance(column_name, str) or not column_name:
            continue
        column_id = (
            f"database:column:{state.connection}.{state.label}."
            f"{table_name}.{column_name}"
        )
        is_foreign_key = column_name in foreign_key_columns
        profile = _column_profile(
            state, table_name, column, column_name, is_foreign_key
        )
        state.add_entity(
            {
                "id": column_id,
                "node_type": "DatabaseColumn",
                "name": column_name,
                "table": table_name,
                "schema": state.label,
                "connection": state.connection,
                "dataType": column.get("type"),
                "isNullable": bool(column.get("nullable", True)),
                "isPrimaryKey": bool(column.get("primary_key", False)),
                "isForeignKey": is_foreign_key,
                "externalToolId": (
                    f"{state.connection}.{state.label}.{table_name}.{column_name}"
                ),
                **({"column_profile": profile} if profile is not None else {}),
            }
        )
        state.add_relationship(table_id, column_id, "hasColumn")


def _add_index_entities(
    state: _CatalogIngestState, table_id: str, table_name: str, indexes: list
) -> None:
    for index in indexes:
        if state.entities_full() or not isinstance(index, dict):
            break
        index_name = index.get("name")
        if not isinstance(index_name, str) or not index_name:
            continue
        index_id = (
            f"database:index:{state.connection}.{state.label}.{table_name}.{index_name}"
        )
        state.add_entity(
            {
                "id": index_id,
                "node_type": "DatabaseIndex",
                "name": index_name,
                "table": table_name,
                "schema": state.label,
                "connection": state.connection,
                "columns": ",".join(index.get("columns") or []),
                "isUnique": bool(index.get("unique", False)),
                "externalToolId": (
                    f"{state.connection}.{state.label}.{table_name}.{index_name}"
                ),
            }
        )
        state.add_relationship(table_id, index_id, "hasIndex")


def _add_table_links(state: _CatalogIngestState, table_id: str, item: dict) -> None:
    """Link the table to the shared table key node of each contract it anchors.

    The key is each contract's normalization of the record's ``table_key``
    (``<database>.<schema>.<table>``, the logical database, never a host). A
    table with no usable key refuses that one edge: its id is appended to
    ``state.refused`` and the table keeps its other edges.
    """
    raw = item.get("table_key")
    for contract_name in TABLE_CONTRACTS:
        contract = get_contract(contract_name)
        try:
            key = normalize_key(contract, raw if isinstance(raw, str) else "")
        except LinkContractError as exc:
            logger.warning("table link key refused for %s: %s", table_id, exc.code)
            state.refused.append(f"{table_id}:{contract_name}")
            continue
        key_id = key_node_id(contract, key)
        state.link_entities.setdefault(
            key_id,
            {
                "id": key_id,
                "node_type": LINK_KEY_NODE_TYPE,
                "contract": contract.name,
                "key": key,
            },
        )
        state.add_relationship(table_id, key_id, HAS_LINK_KEY)


def _add_table_object(
    state: _CatalogIngestState, item: dict, name: str, include_indexes: bool
) -> None:
    table_id = _add_table_entity(state, name)
    _add_table_links(state, table_id, item)
    foreign_key_columns = _add_foreign_key_relationships(
        state, table_id, item.get("foreign_keys") or []
    )
    _add_column_entities(
        state, table_id, name, item.get("columns") or [], foreign_key_columns
    )
    if include_indexes:
        _add_index_entities(state, table_id, name, item.get("indexes") or [])


def _add_catalog_object(
    state: _CatalogIngestState, item: dict, include_indexes: bool
) -> None:
    name = item.get("name")
    object_type = item.get("type")
    if not isinstance(name, str) or not name:
        return
    if object_type == "view":
        _add_view_entity(state, name)
        return
    if object_type != "table":
        return
    _add_table_object(state, item, name, include_indexes)


def catalog_to_entities(
    catalog: dict[str, Any],
    *,
    include_indexes: bool = True,
    max_objects: int = _MAX_OBJECTS,
    samples: ColumnSamples | None = None,
    refused: list[str] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Map one bounded :meth:`SqlApi.schema_catalog` result into graph records.

    With ``samples`` (table -> column -> sampled values) each column entity of a
    sampled table carries the SDK ``column_profile`` facts (type, foreign-key
    flag, distinct ratio, sample count). Each table links to the shared table key
    nodes of the code-to-data and change-stream contracts; a table whose key is
    unusable is appended to ``refused`` (as ``<table id>:<contract>``) and still
    written.
    """
    _validate_max_objects(max_objects)
    _validate_catalog_shape(catalog)

    connection = str(catalog.get("connection") or "default")
    label = _schema_label(catalog.get("schema"))
    schema_id = f"database:schema:{connection}.{label}"
    state = _CatalogIngestState(connection, label, schema_id, max_objects, samples)
    state.add_entity(
        {
            "id": schema_id,
            "node_type": "DatabaseSchema",
            "name": label,
            "connection": connection,
            "sqlDialect": catalog.get("dialect"),
            "externalToolId": f"{connection}.{label}",
        }
    )

    for item in catalog["objects"]:
        if state.entities_full() or not isinstance(item, dict):
            break
        _add_catalog_object(state, item, include_indexes)

    if refused is not None:
        refused.extend(state.refused)
    return state.entities + list(state.link_entities.values()), state.relationships
