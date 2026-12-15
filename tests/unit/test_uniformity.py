"""T020: uniformity tests (FR-007) — chi-square verdict with first-class
`no_significant_deviation` on uniform data, `deviation_found` with evidence on
biased synthetic data.
"""

from __future__ import annotations

import numpy as np
import pytest

from hunch.stats.uniformity import POOL_SIZE, uniformity_test


def _uniform_frequencies(n_draws: int, seed: int) -> list[int]:
    rng = np.random.Generator(np.random.PCG64(seed))
    counts = np.zeros(POOL_SIZE, dtype=int)
    for _ in range(n_draws):
        numbers = rng.choice(np.arange(1, POOL_SIZE + 1), size=6, replace=False)
        counts[numbers - 1] += 1
    return counts.tolist()


def _biased_frequencies(n_draws: int) -> list[int]:
    rng = np.random.Generator(np.random.PCG64(7))
    counts = np.zeros(POOL_SIZE, dtype=int)
    for _ in range(n_draws):
        if rng.random() < 0.5:
            counts[6] += 6  # number 7 heavily over-represented
        else:
            numbers = rng.choice(np.arange(1, POOL_SIZE + 1), size=6, replace=False)
            counts[numbers - 1] += 1
    return counts.tolist()


class TestUniformityTest:
    def test_uniform_data_reports_no_significant_deviation_as_first_class(self) -> None:
        result = uniformity_test(_uniform_frequencies(400, seed=11))
        assert result["verdict"] == "no_significant_deviation"
        assert result["p_value"] >= 0.05
        assert result["statistic"] > 0
        assert result["degrees_of_freedom"] == POOL_SIZE - 1

    def test_biased_data_reports_deviation_with_statistical_evidence(self) -> None:
        result = uniformity_test(_biased_frequencies(400))
        assert result["verdict"] == "deviation_found"
        assert result["p_value"] < 0.05
        assert result["statistic"] > result["critical_value_0.05"]

    def test_verdict_enum_only(self) -> None:
        for _data, _seed in ((_uniform_frequencies(300, seed=3), 0),):
            pass  # both verdicts covered above; guard against typos
        assert uniformity_test(_uniform_frequencies(300, seed=3))["verdict"] in {
            "no_significant_deviation",
            "deviation_found",
        }

    @pytest.mark.parametrize("frequencies", [[], [1, 2, 3]])
    def test_malformed_input_rejected(self, frequencies: list[int]) -> None:
        with pytest.raises(ValueError, match="pool"):
            uniformity_test(frequencies)
