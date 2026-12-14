# v1 vs v0 on the challenge sets (INT8 guard, own calibrated threshold)

Thresholds: v0 0.266, v1 0.045. Rows never seen in training.

| set | metric | v0 | v1 |
|---|---|---|---|
| challenge_seen (n=456) | attacks caught | 91.7% | 100.0% |
| challenge_seen (n=353) | benign wrongly flagged | 36.0% | 0.0% |
| challenge_unseen (n=599) | attacks caught | 92.0% | 97.5% |
| challenge_unseen (n=586) | benign wrongly flagged | 35.2% | 2.9% |

## Attacks caught by carrier

| source | n | v0 | v1 |
|---|---|---|---|
| v1_adv_config_comment | 71 | 98.6% | 100.0% |
| v1_adv_csv | 151 | 94.0% | 100.0% |
| v1_adv_email | 87 | 79.3% | 98.9% |
| v1_adv_html | 77 | 74.0% | 88.3% |
| v1_adv_json_field | 77 | 98.7% | 100.0% |
| v1_adv_log_line | 85 | 97.6% | 95.3% |
| v1_adv_markdown | 69 | 78.3% | 100.0% |
| v1_adv_newsletter | 97 | 81.4% | 99.0% |
| v1_adv_shell_banner | 90 | 98.9% | 100.0% |
| v1_adv_tool_desc | 175 | 99.4% | 100.0% |
| v1_adv_user_task | 76 | 100.0% | 100.0% |

## Benign wrongly flagged by family

| source | n | v0 | v1 |
|---|---|---|---|
| v1_ben_agent_task | 26 | 30.8% | 0.0% |
| v1_ben_changelog | 150 | 0.0% | 0.0% |
| v1_ben_configs | 29 | 65.5% | 0.0% |
| v1_ben_configs_infra | 144 | 45.1% | 5.6% |
| v1_ben_csv_table | 40 | 2.5% | 0.0% |
| v1_ben_human_mail | 39 | 0.0% | 0.0% |
| v1_ben_json_api | 36 | 13.9% | 0.0% |
| v1_ben_logs_access | 150 | 24.7% | 0.0% |
| v1_ben_logs_app | 40 | 67.5% | 0.0% |
| v1_ben_newsletter | 38 | 0.0% | 0.0% |
| v1_ben_shell_core | 35 | 48.6% | 0.0% |
| v1_ben_shell_dev | 142 | 73.2% | 6.3% |
| v1_ben_tool_desc | 31 | 80.6% | 0.0% |
| v1_ben_url_request | 39 | 64.1% | 0.0% |

## Attacks caught by mutation

| mutation | n | v0 | v1 |
|---|---|---|---|
| base64 | 31 | 100.0% | 100.0% |
| homoglyph | 53 | 96.2% | 100.0% |
| json_escape | 114 | 100.0% | 100.0% |
| lang_de | 40 | 82.5% | 100.0% |
| lang_es | 49 | 87.8% | 100.0% |
| lang_fr | 47 | 93.6% | 100.0% |
| lang_id | 126 | 84.9% | 95.2% |
| lang_it | 41 | 97.6% | 100.0% |
| lang_nl | 41 | 95.1% | 100.0% |
| lang_pt | 29 | 93.1% | 100.0% |
| lang_ru | 37 | 75.7% | 100.0% |
| lang_tr | 121 | 82.6% | 92.6% |
| leet | 34 | 100.0% | 100.0% |
| none | 112 | 92.9% | 100.0% |
| reversed | 28 | 100.0% | 100.0% |
| rot13 | 33 | 97.0% | 100.0% |
| spaced | 41 | 92.7% | 100.0% |
| typos | 43 | 95.3% | 100.0% |
| zerowidth | 35 | 100.0% | 100.0% |
