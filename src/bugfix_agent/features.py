"""Optional agent improvements, each switched on separately so its effect can be measured.

With no features enabled the agent behaves exactly like the original version
(the "baseline"), so benchmark results stay comparable across versions.
"""

from __future__ import annotations

from dataclasses import dataclass, fields

DESCRIPTIONS = {
    "prerun": "run the test suite before the agent starts and include the output in the task",
    "review": "the first time the agent says it's done, ask it to check its fix against the issue's examples",
    "gate": "don't accept 'fixed' while the test suite fails",
    "outline": "add an `outline` tool listing classes and functions with line numbers",
    "trim": "shorten older tool outputs in the conversation to save tokens",
    "edit_hints": "when an edit includes line numbers copied from read_file, remove them and say so",
}


@dataclass(frozen=True)
class Features:
    prerun: bool = False
    review: bool = False
    gate: bool = False
    outline: bool = False
    trim: bool = False
    edit_hints: bool = False

    @classmethod
    def parse(cls, text: str | None) -> "Features":
        """'' or 'baseline' -> none; 'all' -> every feature; 'gate,outline' -> those."""
        names = [n.strip().lower() for n in (text or "").split(",") if n.strip()]
        if not names or names == ["baseline"]:
            return cls()
        if names == ["all"]:
            return cls(**{f.name: True for f in fields(cls)})
        unknown = set(names) - {f.name for f in fields(cls)}
        if unknown:
            valid = ", ".join(f.name for f in fields(cls))
            raise ValueError(f"Unknown feature(s): {', '.join(sorted(unknown))}. Valid: {valid}, all.")
        return cls(**{name: True for name in names})

    @property
    def enabled(self) -> list[str]:
        return [f.name for f in fields(self) if getattr(self, f.name)]

    @property
    def label(self) -> str:
        names = self.enabled
        if not names:
            return "baseline"
        if len(names) == len(fields(self)):
            return "all-features"
        return "+".join(names)
