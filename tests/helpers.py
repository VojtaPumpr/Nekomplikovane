from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from xml_parser.mapping import Mapper
from xml_parser.spec import DEFAULT_SPEC_DIR, SpecManager
from xml_parser.timeanchor import get_timezone, parse_anchor


class TempSpec:
    def __init__(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name) / "spec"
        shutil.copytree(DEFAULT_SPEC_DIR, self.path)
        self.spec = SpecManager(self.path, update=True)

    def close(self) -> None:
        self._tmp.cleanup()

    def __enter__(self) -> "TempSpec":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


def map_patient(patient, spec: SpecManager) -> list[dict]:
    mapper = Mapper(
        spec=spec,
        anchor=parse_anchor(spec.anchor),
        tz=get_timezone(spec.timezone),
        base_url=spec.base_url,
        version=spec.version,
    )
    return mapper.build_patient(patient)


def resources_of_type(resources: list[dict], resource_type: str) -> list[dict]:
    return [resource for resource in resources if resource["resourceType"] == resource_type]
