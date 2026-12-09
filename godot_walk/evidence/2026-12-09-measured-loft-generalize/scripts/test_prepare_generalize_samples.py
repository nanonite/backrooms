"""Unit tests for the #383 second-source sampling plan (no video decode)."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import prepare_generalize_samples as sampler


def test_sample_indices_are_inclusive_and_uniform() -> None:
    indices = sampler.sample_indices(0, 190, count=20)
    assert indices[0] == 0
    assert indices[-1] == 190
    assert len(indices) == 20
    assert indices == sorted(set(indices))


def test_the_two_samplings_are_disjoint() -> None:
    first = {spec.source_index for spec in sampler.sample_plan("A")}
    second = {spec.source_index for spec in sampler.sample_plan("B")}
    assert first
    assert second
    assert not first & second


def test_each_plan_has_the_fifteen_two_three_split() -> None:
    for label in ("A", "B"):
        groups = [spec.group for spec in sampler.sample_plan(label)]
        assert groups.count("train") == 15
        assert groups.count("near") == 2
        assert groups.count("far") == 3


def test_plan_indices_stay_inside_the_segment() -> None:
    for label in ("A", "B"):
        for spec in sampler.sample_plan(label):
            assert sampler.SEGMENT_START <= spec.source_index <= sampler.SEGMENT_END
