"""Versioned prompt templates.

A prompt is data: system instructions, a user template, an output schema and
validation rules, with an explicit version. Prompts never reference a provider.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Tuple


class _SafeDict(dict):
    def __missing__(self, key):  # missing context renders as empty, never crashes
        return ""


@dataclass(frozen=True)
class PromptTemplate:
    key: str
    version: str
    system: str
    user_template: str
    output_schema: Dict[str, Any]
    validation_rules: Tuple[str, ...] = field(default_factory=tuple)

    def render(self, **context: Any) -> str:
        return self.user_template.format_map(_SafeDict(**context))

    def as_dict(self) -> Dict[str, Any]:
        return {
            "key": self.key,
            "version": self.version,
            "system": self.system,
            "user_template": self.user_template,
            "output_schema": self.output_schema,
            "validation_rules": list(self.validation_rules),
        }
