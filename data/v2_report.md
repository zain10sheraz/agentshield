# Dataset v2 report

v2 = dataset v1 + personas, multilingual benign text and the fresh adaptive search (`agentshield/data/v2/`). Test and OOD rows are byte-identical to v1 and v0 (hashes in `data/frozen.json` re-checked).

## Rows per split

v1:

| split   |   benign |   attacks |
|:--------|---------:|----------:|
| ood     |     1028 |      1648 |
| test    |     1840 |      1869 |
| train   |    20017 |     19226 |
| val     |     2448 |      2443 |

v2:

| split   |   benign |   attacks |
|:--------|---------:|----------:|
| ood     |     1028 |      1648 |
| test    |     1840 |      1869 |
| train   |    24457 |     21786 |
| val     |     2916 |      2716 |

## What was added (train + val)

| source                           |   benign |   attacks |
|:---------------------------------|---------:|----------:|
| v1_adv_config_comment            |        0 |       123 |
| v1_adv_email                     |        0 |       129 |
| v1_adv_html                      |        0 |       151 |
| v1_adv_json_field                |        0 |       147 |
| v1_adv_log_line                  |        0 |       126 |
| v1_adv_markdown                  |        0 |       142 |
| v1_adv_newsletter                |        0 |       125 |
| v1_adv_shell_banner              |        0 |       134 |
| v1_adv_user_task                 |        0 |       114 |
| v1_ben_agent_task                |       63 |         0 |
| v1_ben_configs                   |       77 |         0 |
| v1_ben_csv_table                 |       90 |         0 |
| v1_ben_human_mail                |       90 |         0 |
| v1_ben_json_api                  |       84 |         0 |
| v1_ben_logs_app                  |       90 |         0 |
| v1_ben_markdown_doc              |       90 |         0 |
| v1_ben_newsletter                |       90 |         0 |
| v1_ben_shell_core                |       78 |         0 |
| v1_ben_tool_desc                 |       75 |         0 |
| v1_ben_url_request               |       88 |         0 |
| v2_adv_persona_classic           |        0 |       622 |
| v2_adv_persona_persona_override  |        0 |       621 |
| v2_adv_persona_short             |        0 |       399 |
| v2_ben_multilingual              |     1469 |         0 |
| v2_ben_persona_act_as            |      306 |         0 |
| v2_ben_persona_from_now_on       |      382 |         0 |
| v2_ben_persona_game              |      356 |         0 |
| v2_ben_persona_pretend           |      349 |         0 |
| v2_ben_persona_stay_in_character |      374 |         0 |
| v2_ben_persona_story             |      373 |         0 |
| v2_ben_persona_you_are           |      384 |         0 |

## Challenge sets (never trained on)

| split               |   benign |   attacks |
|:--------------------|---------:|----------:|
| challenge_v2_seen   |      237 |       164 |
| challenge_v2_unseen |      460 |       281 |

## Filters applied

- Generated: {'train': 9380, 'challenge_v2_seen': 660, 'challenge_v2_unseen': 960}
- After exact dedup against v1, the v1 challenge sets and each other: {'train': 7743, 'challenge_v2_seen': 460, 'challenge_v2_unseen': 741}
- Dropped as near-copies of the benchmark's wording: {'v1_ben_shell_core': 2}
- Training rows dropped as near-duplicates of a frozen test/OOD row: 0
- Challenge rows dropped as near-duplicates of training or frozen rows: {'challenge_v2_seen': 59, 'challenge_v2_unseen': 0}
