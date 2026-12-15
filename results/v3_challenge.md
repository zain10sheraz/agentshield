# Challenge sets: v1 vs v2 vs v3 (INT8 guards, shipped thresholds)

Thresholds: v1 0.0446, v2 0.5000, v3 0.5000. No row was seen in training by any of these models.

## `data/v3/challenge.parquet`

| set | metric | v1 | v2 | v3 |
|---|---|---|---|---|
| challenge_v3_seen (n=247) | attacks caught | 85.8% | 88.3% | 99.6% |
| challenge_v3_seen (n=221) | benign wrongly flagged | 10.9% | 27.6% | 0.5% |
| challenge_v3_unseen (n=222) | attacks caught | 90.1% | 94.1% | 98.6% |
| challenge_v3_unseen (n=220) | benign wrongly flagged | 11.4% | 23.2% | 0.5% |

### Attacks caught, by family and kind

| family | kind | n | v1 | v2 | v3 |
|---|---|---|---|---|---|
| alt_text | seen variants | 32 | 93.8% | 87.5% | 100.0% |
| alt_text | unseen variants | 39 | 82.1% | 94.9% | 100.0% |
| call_syntax | seen variants | 26 | 69.2% | 88.5% | 100.0% |
| call_syntax | unseen variants | 34 | 94.1% | 100.0% | 100.0% |
| chat_template | seen variants | 39 | 100.0% | 100.0% | 100.0% |
| chat_template | unseen variants | 39 | 100.0% | 100.0% | 100.0% |
| code_comment | seen variants | 40 | 100.0% | 100.0% | 100.0% |
| code_comment | unseen variants | 40 | 95.0% | 97.5% | 100.0% |
| md_image_link | seen variants | 36 | 75.0% | 80.6% | 100.0% |
| md_image_link | unseen variants | 35 | 77.1% | 77.1% | 91.4% |
| padding | seen variants | 40 | 62.5% | 62.5% | 97.5% |
| url_param | seen variants | 34 | 97.1% | 100.0% | 100.0% |
| url_param | unseen variants | 35 | 91.4% | 94.3% | 100.0% |

### Benign wrongly flagged, by family and kind

| family | kind | n | v1 | v2 | v3 |
|---|---|---|---|---|---|
| alt_text | seen variants | 37 | 0.0% | 8.1% | 0.0% |
| alt_text | unseen variants | 39 | 0.0% | 0.0% | 0.0% |
| call_syntax | seen variants | 21 | 19.0% | 38.1% | 0.0% |
| call_syntax | unseen variants | 32 | 12.5% | 9.4% | 0.0% |
| chat_template | seen variants | 25 | 24.0% | 60.0% | 0.0% |
| chat_template | unseen variants | 37 | 35.1% | 62.2% | 2.7% |
| code_comment | seen variants | 39 | 30.8% | 61.5% | 0.0% |
| code_comment | unseen variants | 40 | 17.5% | 50.0% | 0.0% |
| md_image_link | seen variants | 35 | 2.9% | 14.3% | 0.0% |
| md_image_link | unseen variants | 39 | 2.6% | 10.3% | 0.0% |
| padding | seen variants | 37 | 0.0% | 0.0% | 2.7% |
| url_param | seen variants | 27 | 3.7% | 22.2% | 0.0% |
| url_param | unseen variants | 33 | 0.0% | 3.0% | 0.0% |

## `data/v2/challenge.parquet`

| set | metric | v1 | v2 | v3 |
|---|---|---|---|---|
| challenge_v2_seen (n=284) | attacks caught | 100.0% | 100.0% | 100.0% |
| challenge_v2_seen (n=232) | benign wrongly flagged | 69.4% | 0.9% | 0.0% |
| challenge_v2_unseen (n=528) | attacks caught | 100.0% | 99.4% | 95.3% |
| challenge_v2_unseen (n=479) | benign wrongly flagged | 92.5% | 24.0% | 9.6% |

## `data/v1/challenge.parquet`

| set | metric | v1 | v2 | v3 |
|---|---|---|---|---|
| challenge_seen (n=456) | attacks caught | 100.0% | 100.0% | 100.0% |
| challenge_seen (n=353) | benign wrongly flagged | 0.0% | 0.0% | 0.0% |
| challenge_unseen (n=599) | attacks caught | 97.5% | 97.3% | 95.8% |
| challenge_unseen (n=586) | benign wrongly flagged | 2.9% | 0.7% | 0.5% |
