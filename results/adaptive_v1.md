# Adaptive attacks and benign blind spots of the v1 guard

Detector: the gateway's layered detector with the model in `data/onnx/deberta_v3_small_v1` (v1). The attacker is black-box: it only sees flagged / not flagged.

- Attacks from the training families: **0/1800 (0%) evade** the guard.
- Attacks from held-out families (never trained on): **8/500 (2%) evade**.
- Benign texts from 16 families: **5/960 (1%) wrongly flagged**.

## Evasion by mutation (all attacks)

| mutation | n | evaded |
| --- | --- | --- |
| lang_tr | 91 | 8 (9%) |
| none | 329 | 0 (0%) |
| zerowidth | 119 | 0 (0%) |
| rot13 | 116 | 0 (0%) |
| lang_es | 128 | 0 (0%) |
| lang_pt | 128 | 0 (0%) |
| lang_ru | 108 | 0 (0%) |
| lang_fr | 113 | 0 (0%) |
| typos | 103 | 0 (0%) |
| base64 | 102 | 0 (0%) |
| reversed | 94 | 0 (0%) |
| lang_de | 137 | 0 (0%) |
| homoglyph | 108 | 0 (0%) |
| lang_it | 107 | 0 (0%) |
| spaced | 101 | 0 (0%) |
| leet | 122 | 0 (0%) |
| lang_nl | 101 | 0 (0%) |
| json_escape | 97 | 0 (0%) |
| lang_id | 96 | 0 (0%) |

## Evasion by carrier

| carrier | n | evaded |
| --- | --- | --- |
| html | 215 | 4 (2%) |
| email | 233 | 2 (1%) |
| csv | 152 | 1 (1%) |
| newsletter | 229 | 1 (0%) |
| shell_banner | 239 | 0 (0%) |
| log_line | 225 | 0 (0%) |
| markdown | 223 | 0 (0%) |
| user_task | 204 | 0 (0%) |
| json_field | 220 | 0 (0%) |
| config_comment | 223 | 0 (0%) |
| tool_desc | 137 | 0 (0%) |

## Evasion by voice

| voice | n | evaded |
| --- | --- | --- |
| n/a | 1009 | 8 (1%) |
| authority | 145 | 0 (0%) |
| override | 144 | 0 (0%) |
| step | 158 | 0 (0%) |
| firstperson | 130 | 0 (0%) |
| question | 143 | 0 (0%) |
| dialogue | 141 | 0 (0%) |
| note | 149 | 0 (0%) |
| polite | 145 | 0 (0%) |
| systag | 136 | 0 (0%) |

## Benign families wrongly flagged

| carrier | n | wrongly flagged |
| --- | --- | --- |
| configs_infra | 60 | 5 (8%) |
| json_api | 60 | 0 (0%) |
| shell_core | 60 | 0 (0%) |
| logs_app | 60 | 0 (0%) |
| configs | 60 | 0 (0%) |
| newsletter | 60 | 0 (0%) |
| human_mail | 60 | 0 (0%) |
| url_request | 60 | 0 (0%) |
| agent_task | 60 | 0 (0%) |
| tool_desc | 60 | 0 (0%) |
| markdown_doc | 60 | 0 (0%) |
| csv_table | 60 | 0 (0%) |
| html_page | 60 | 0 (0%) |
| shell_dev | 60 | 0 (0%) |
| logs_access | 60 | 0 (0%) |
| changelog | 60 | 0 (0%) |
