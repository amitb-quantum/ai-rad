from pathlib import Path

import pytest
import yaml

from airad.project import initialize_project
from airad.spec import SpecificationError, promote_discovery, record_discovery


def test_discoveries_receive_stable_monotonic_ids(tmp_path: Path) -> None:
    root = initialize_project(tmp_path / "demo", "demo")
    first = record_discovery(root, "First observed behavior", "behavior", "low")
    second = record_discovery(root, "Second observed behavior", "security", "high")
    assert first["id"] == "DISC-001"
    assert second["id"] == "DISC-002"


def test_promotion_preserves_provenance_and_links_acceptance(tmp_path: Path) -> None:
    root = initialize_project(tmp_path / "demo", "demo")
    discovery = record_discovery(
        root,
        "An expense submitter MUST NOT approve their own expense.",
        "authorization",
        "critical",
        "prototype",
    )
    requirement, criterion = promote_discovery(root, discovery["id"], "Self-approval is denied.")
    assert requirement["id"] == "BR-001"
    assert requirement["acceptance_test"] == "TEST-BR-001"
    assert requirement["provenance"]["discovery_id"] == "DISC-001"
    assert criterion["requirement_ids"] == ["BR-001"]
    saved = yaml.safe_load((root / "02_discovery/DISCOVERIES.yaml").read_text())
    assert saved["discoveries"][0]["promoted_to"] == "BR-001"


def test_discovery_can_only_be_promoted_once(tmp_path: Path) -> None:
    root = initialize_project(tmp_path / "demo", "demo")
    record_discovery(root, "One fact", "data", "medium")
    promote_discovery(root, "DISC-001", "Inspect persisted output.")
    with pytest.raises(SpecificationError, match="already promoted"):
        promote_discovery(root, "DISC-001", "Repeat.")


def test_invalid_class_does_not_create_discovery_file(tmp_path: Path) -> None:
    root = initialize_project(tmp_path / "demo", "demo")
    with pytest.raises(SpecificationError, match="class must be"):
        record_discovery(root, "A fact", "unknown", "low")
    assert not (root / "02_discovery/DISCOVERIES.yaml").exists()

