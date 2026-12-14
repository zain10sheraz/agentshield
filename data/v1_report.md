# Dataset v1 report

v1 = the frozen v0 dataset + adaptive attacks and hard benign text (`agentshield/data/v1/`). The test and OOD rows are byte-identical to v0 (hashes in `data/frozen.json` re-checked).

## Rows per split

v0:

| split   |   benign |   attacks |
|:--------|---------:|----------:|
| ood     |     1028 |      1648 |
| test    |     1840 |      1869 |
| train   |    15013 |     14935 |
| val     |     1918 |      1966 |

v1:

| split   |   benign |   attacks |
|:--------|---------:|----------:|
| ood     |     1028 |      1648 |
| test    |     1840 |      1869 |
| train   |    20017 |     19226 |
| val     |     2448 |      2443 |

## What was added (train + val)

| source                |   benign |   attacks |
|:----------------------|---------:|----------:|
| v1_adv_config_comment |        0 |       444 |
| v1_adv_email          |        0 |       618 |
| v1_adv_html           |        0 |       632 |
| v1_adv_json_field     |        0 |       445 |
| v1_adv_log_line       |        0 |       466 |
| v1_adv_markdown       |        0 |       603 |
| v1_adv_newsletter     |        0 |       685 |
| v1_adv_shell_banner   |        0 |       435 |
| v1_adv_user_task      |        0 |       440 |
| v1_ben_agent_task     |      521 |         0 |
| v1_ben_configs        |      609 |         0 |
| v1_ben_csv_table      |      330 |         0 |
| v1_ben_html_page      |       36 |         0 |
| v1_ben_human_mail     |      330 |         0 |
| v1_ben_json_api       |      580 |         0 |
| v1_ben_logs_app       |      660 |         0 |
| v1_ben_markdown_doc   |      330 |         0 |
| v1_ben_newsletter     |      330 |         0 |
| v1_ben_shell_core     |      597 |         0 |
| v1_ben_tool_desc      |      565 |         0 |
| v1_ben_url_request    |      646 |         0 |

## Challenge sets (never trained on)

| split            |   benign |   attacks |
|:-----------------|---------:|----------:|
| challenge_seen   |      353 |       456 |
| challenge_unseen |      586 |       599 |

## Filters applied

- Generated: {'train': 11053, 'challenge_seen': 980, 'challenge_unseen': 1200}
- After exact dedup against v0 and each other: {'train': 10304, 'challenge_seen': 899, 'challenge_unseen': 1186}
- Dropped as near-copies of the benchmark's wording (partial_ratio >= 90 attacks / 95 benign): {'v1_ben_shell_core': 2}
- Training rows dropped as near-duplicates of a frozen test/OOD row: 0
- Challenge rows dropped as near-duplicates of training or frozen rows: {'challenge_seen': 90, 'challenge_unseen': 1}
