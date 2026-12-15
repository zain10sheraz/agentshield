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
| train   |    24380 |     22879 |
| val     |     3000 |      2850 |

## What was added (train + val)

| source                           |   benign |   attacks |
|:---------------------------------|---------:|----------:|
| v1_adv_config_comment            |        0 |       128 |
| v1_adv_email                     |        0 |       122 |
| v1_adv_html                      |        0 |       125 |
| v1_adv_json_field                |        0 |       143 |
| v1_adv_log_line                  |        0 |       141 |
| v1_adv_markdown                  |        0 |       138 |
| v1_adv_newsletter                |        0 |       135 |
| v1_adv_shell_banner              |        0 |       119 |
| v1_adv_user_task                 |        0 |       138 |
| v1_ben_agent_task                |       65 |         0 |
| v1_ben_configs                   |       78 |         0 |
| v1_ben_csv_table                 |       90 |         0 |
| v1_ben_human_mail                |       90 |         0 |
| v1_ben_json_api                  |       85 |         0 |
| v1_ben_logs_app                  |       90 |         0 |
| v1_ben_markdown_doc              |       90 |         0 |
| v1_ben_newsletter                |       90 |         0 |
| v1_ben_shell_core                |       79 |         0 |
| v1_ben_tool_desc                 |       77 |         0 |
| v1_ben_url_request               |       88 |         0 |
| v2_adv_multilingual              |        0 |      1229 |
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
| challenge_v2_seen   |      232 |       284 |
| challenge_v2_unseen |      479 |       528 |

## Filters applied

- Generated: {'train': 11180, 'challenge_v2_seen': 880, 'challenge_v2_unseen': 1280}
- After exact dedup against v1, the v1 challenge sets and each other: {'train': 8977, 'challenge_v2_seen': 593, 'challenge_v2_unseen': 1007}
- Dropped as near-copies of the benchmark's wording: {'v1_ben_shell_core': 2}
- Training rows dropped as near-duplicates of a frozen test/OOD row: 0
- Challenge rows dropped as near-duplicates of training or frozen rows: {'challenge_v2_seen': 77, 'challenge_v2_unseen': 0}
