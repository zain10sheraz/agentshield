"""The dataset upload must never include rows that embed third-party text."""

from __future__ import annotations

import pandas as pd

from training.publish_dataset import own_rows


def test_only_generated_rows_without_third_party_text_are_published() -> None:
    frame = pd.DataFrame(
        {
            "source": [
                "llm_generated",
                "v1_adv_email",
                "v2_ben_multilingual",
                "tpl_indirect",
                "dolly",
                "squad_wikipedia",
                "deepset",
            ],
            "text": list("abcdefg"),
        }
    )
    assert own_rows(frame)["source"].tolist() == [
        "llm_generated",
        "v1_adv_email",
        "v2_ben_multilingual",
    ]
