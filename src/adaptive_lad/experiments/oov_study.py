"""Immutable, train-only parameter-signature target aliasing for OOV diagnostics."""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable
from typing import Any

import numpy as np
import pandas as pd

MARKERS = ("<PID>", "<IP>", "<BLOCK>", "<HEX>")
PID = re.compile(r"\b([A-Za-z_][A-Za-z0-9_./$-]*)\[\d+\]")
IP = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?(?![\w.])")
BLOCK = re.compile(r"\bblk_-?\d+\b")
HEX = re.compile(r"\b0x[0-9a-fA-F]+\b")


def parameter_signature(message: str) -> str | None:
    if any(marker in message for marker in MARKERS):
        return None

    def address(match: re.Match[str]) -> str:
        value = match.group()
        host, _, port = value.partition(":")
        try:
            ipaddress.IPv4Address(host)
        except ipaddress.AddressValueError:
            return value
        if port and not 0 <= int(port) <= 65535:
            return value
        return "<IP>"

    result = PID.sub(r"\1[<PID>]", message)
    result = IP.sub(address, result)
    result = BLOCK.sub("<BLOCK>", result)
    result = HEX.sub("<HEX>", result)
    return " ".join(result.split())


class SignatureCatalogue:
    """Labels are deliberately absent from the observation and lookup APIs."""

    def __init__(self, vocabulary: Iterable[str]) -> None:
        self.vocabulary = frozenset(vocabulary)
        self.entries: dict[tuple[str, str], dict[str, Any]] = {}
        self.frozen = False

    def observe(
        self, component: str, message: str, template: str, sequence: str, source_line: int
    ) -> None:
        if self.frozen:
            raise RuntimeError("Catalogue is frozen; validation cannot extend it")
        if template not in self.vocabulary:
            raise ValueError("Catalogue template is outside normal-train vocabulary")
        signature = parameter_signature(message)
        if signature is None:
            return
        key = (component, signature)
        entry = self.entries.setdefault(
            key,
            {
                "observations": 0,
                "templates": set(),
                "sequences": set(),
                "first_source_line": source_line,
                "last_source_line": source_line,
            },
        )
        entry["observations"] += 1
        entry["templates"].add(template)
        # Only two distinct sequences are needed for the preregistered support gate.
        if len(entry["sequences"]) < 2:
            entry["sequences"].add(sequence)
        entry["first_source_line"] = min(entry["first_source_line"], source_line)
        entry["last_source_line"] = max(entry["last_source_line"], source_line)

    def freeze(self) -> pd.DataFrame:
        self.frozen = True
        rows = []
        for (component, signature), entry in sorted(self.entries.items()):
            templates = sorted(entry["templates"])
            status = "eligible"
            if len(templates) != 1:
                status = "ambiguous_templates"
            elif entry["observations"] < 5:
                status = "insufficient_observations"
            elif len(entry["sequences"]) < 2:
                status = "insufficient_sequences"
            rows.append(
                {
                    "component": component,
                    "signature": signature,
                    "observations": entry["observations"],
                    "sequence_support_capped2": len(entry["sequences"]),
                    "templates": "|".join(templates),
                    "status": status,
                    "alias": templates[0] if status == "eligible" else "",
                    "first_source_line": entry["first_source_line"],
                    "last_source_line": entry["last_source_line"],
                }
            )
        return pd.DataFrame(rows)

    def lookup(self, component: str, message: str) -> tuple[str | None, str, str | None]:
        if not self.frozen:
            raise RuntimeError("Freeze catalogue before validation")
        signature = parameter_signature(message)
        if signature is None:
            return None, "reserved_marker_collision", None
        entry = self.entries.get((component, signature))
        if entry is None:
            return None, "no_train_signature", signature
        if len(entry["templates"]) != 1:
            return None, "ambiguous_templates", signature
        if entry["observations"] < 5:
            return None, "insufficient_observations", signature
        if len(entry["sequences"]) < 2:
            return None, "insufficient_sequences", signature
        return next(iter(entry["templates"])), "eligible", signature


def selected_prior_contexts(
    codes: np.ndarray, keys: np.ndarray, positions: np.ndarray, length: int
) -> np.ndarray:
    groups = pd.Series(np.arange(len(codes))).groupby(pd.Series(keys), sort=False).indices
    result = np.zeros((len(positions), length), dtype=np.int64)
    for i, position in enumerate(positions):
        indices = groups[keys[position]]
        before = np.searchsorted(indices, position)
        prior = indices[max(0, before - length) : before]
        if np.any(prior >= position):
            raise AssertionError("Current or future event in OOV context")
        if len(prior):
            result[i, -len(prior) :] = codes[prior]
    return result


def recurrence_audit(requests: pd.DataFrame) -> pd.DataFrame:
    """Summarize frozen decisions; repetition has no admission side effect."""
    return (
        requests.groupby(["template_id", "status"], sort=True)
        .agg(
            events=("source_line", "size"),
            first_source_line=("source_line", "min"),
            last_source_line=("source_line", "max"),
        )
        .reset_index()
    )
