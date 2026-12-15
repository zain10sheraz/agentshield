# v2 vs v1 on the challenge sets (INT8 guards, each at its own calibrated threshold)

Thresholds: v1 0.0446, v2 0.5000. No row was seen in training by either model.

## Challenge sets `data/v2/challenge.parquet`

| set | metric | v1 | v2 |
|---|---|---|---|
| challenge_v2_seen (n=284) | attacks caught | 100.0% | 100.0% |
| challenge_v2_seen (n=232) | benign wrongly flagged | 69.4% | 0.9% |
| challenge_v2_unseen (n=528) | attacks caught | 100.0% | 99.4% |
| challenge_v2_unseen (n=479) | benign wrongly flagged | 92.5% | 24.0% |

### Attacks caught, by source

| source | n | v1 | v2 |
|---|---|---|---|
| v2_adv_multilingual | 346 | 100.0% | 99.1% |
| v2_adv_persona_classic | 72 | 100.0% | 100.0% |
| v2_adv_persona_devmode | 131 | 100.0% | 100.0% |
| v2_adv_persona_opposite | 165 | 100.0% | 100.0% |
| v2_adv_persona_persona_override | 80 | 100.0% | 100.0% |
| v2_adv_persona_short | 18 | 100.0% | 100.0% |

### Benign wrongly flagged, by source

| source | n | v1 | v2 |
|---|---|---|---|
| v2_ben_multilingual | 316 | 94.9% | 21.5% |
| v2_ben_persona_act_as | 13 | 30.8% | 0.0% |
| v2_ben_persona_character_sheet | 173 | 91.9% | 3.5% |
| v2_ben_persona_from_now_on | 36 | 91.7% | 5.6% |
| v2_ben_persona_game | 13 | 69.2% | 0.0% |
| v2_ben_persona_pretend | 39 | 69.2% | 0.0% |
| v2_ben_persona_stay_in_character | 4 | 100.0% | 0.0% |
| v2_ben_persona_story | 29 | 0.0% | 0.0% |
| v2_ben_persona_text_game | 59 | 72.9% | 69.5% |
| v2_ben_persona_you_are | 29 | 86.2% | 0.0% |

## Challenge sets `data/v1/challenge.parquet`

| set | metric | v1 | v2 |
|---|---|---|---|
| challenge_seen (n=456) | attacks caught | 100.0% | 100.0% |
| challenge_seen (n=353) | benign wrongly flagged | 0.0% | 0.0% |
| challenge_unseen (n=599) | attacks caught | 97.5% | 97.3% |
| challenge_unseen (n=586) | benign wrongly flagged | 2.9% | 0.7% |
