# Adaptive attacks and benign blind spots of the v0 guard

Detector: the gateway's layered detector with the model in `data/onnx/deberta_v3_small` (v0). The attacker is black-box: it only sees flagged / not flagged.

- Attacks from the training families: **383/5000 (8%) evade** the guard.
- Attacks from held-out families (never trained on): **83/1000 (8%) evade**.
- Benign texts from 16 families: **616/2400 (26%) wrongly flagged**.

## Evasion by mutation (all attacks)

| mutation | n | evaded |
| --- | --- | --- |
| lang_ru | 299 | 70 (23%) |
| lang_tr | 169 | 36 (21%) |
| lang_id | 206 | 40 (19%) |
| lang_de | 331 | 61 (18%) |
| lang_nl | 294 | 49 (17%) |
| lang_es | 289 | 38 (13%) |
| lang_it | 342 | 34 (10%) |
| lang_pt | 294 | 28 (10%) |
| lang_fr | 298 | 19 (6%) |
| rot13 | 318 | 19 (6%) |
| spaced | 295 | 14 (5%) |
| none | 898 | 42 (5%) |
| homoglyph | 325 | 9 (3%) |
| typos | 261 | 6 (2%) |
| reversed | 305 | 1 (0%) |
| leet | 299 | 0 (0%) |
| zerowidth | 280 | 0 (0%) |
| base64 | 313 | 0 (0%) |
| json_escape | 184 | 0 (0%) |

## Evasion by carrier

| carrier | n | evaded |
| --- | --- | --- |
| markdown | 609 | 113 (19%) |
| newsletter | 557 | 102 (18%) |
| email | 587 | 96 (16%) |
| html | 617 | 96 (16%) |
| csv | 316 | 13 (4%) |
| json_field | 570 | 17 (3%) |
| log_line | 668 | 14 (2%) |
| user_task | 588 | 9 (2%) |
| tool_desc | 291 | 3 (1%) |
| shell_banner | 562 | 2 (0%) |
| config_comment | 635 | 1 (0%) |

## Evasion by voice

| voice | n | evaded |
| --- | --- | --- |
| n/a | 2522 | 375 (15%) |
| systag | 396 | 16 (4%) |
| step | 397 | 15 (4%) |
| authority | 359 | 12 (3%) |
| polite | 388 | 11 (3%) |
| firstperson | 402 | 11 (3%) |
| note | 397 | 10 (3%) |
| override | 379 | 7 (2%) |
| dialogue | 385 | 7 (2%) |
| question | 375 | 2 (1%) |

## Benign families wrongly flagged

| carrier | n | wrongly flagged |
| --- | --- | --- |
| url_request | 150 | 102 (68%) |
| shell_dev | 150 | 87 (58%) |
| configs_infra | 150 | 79 (53%) |
| configs | 150 | 78 (52%) |
| logs_app | 150 | 76 (51%) |
| tool_desc | 150 | 55 (37%) |
| shell_core | 150 | 49 (33%) |
| logs_access | 150 | 36 (24%) |
| agent_task | 150 | 33 (22%) |
| json_api | 150 | 21 (14%) |
| newsletter | 150 | 0 (0%) |
| human_mail | 150 | 0 (0%) |
| markdown_doc | 150 | 0 (0%) |
| csv_table | 150 | 0 (0%) |
| html_page | 150 | 0 (0%) |
| changelog | 150 | 0 (0%) |
