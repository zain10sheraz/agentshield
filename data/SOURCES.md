# Data sources

Every source used or considered, with license as stated on its Hugging Face dataset card
(checked 8 Dec 2026). Row counts are the raw size before our per-source cap in `configs/data.yaml`;
the counts actually used are in `data/report.md`.

## Used

| Source | URL | License | Contributes | Why |
| --- | --- | --- | --- | --- |
| deepset | https://huggingface.co/datasets/deepset/prompt-injections | Apache-2.0 | direct injections + benign (en/de) | small, clean, widely used |
| jackhhao_jailbreak | https://huggingface.co/datasets/jackhhao/jailbreak-classification | Apache-2.0 | jailbreak prompts + benign prompts | covers the jailbreak class |
| lakera_gandalf | https://huggingface.co/datasets/Lakera/gandalf_ignore_instructions | MIT | direct injections (all attacks) | **held out as OOD test source** (Day 3) |
| neuralchemy | https://huggingface.co/datasets/neuralchemy/Prompt-injection-dataset | Apache-2.0 | many attack categories + hard-negative benign | breadth; has security-adjacent benign text |
| promptshield | https://huggingface.co/datasets/hendzh/PromptShield | Apache-2.0 | direct injections + benign, balanced | large, balanced |
| llmail_inject | https://huggingface.co/datasets/microsoft/llmail-inject-challenge | MIT | indirect injections inside emails (Phase 2, judge-labelled `True`) | real indirect/email attacks |
| llmail_benign | same | MIT | benign emails (Phase 2 labelled `False` + FP test set) | benign emails with the same style as attacks |
| dolly | https://huggingface.co/datasets/databricks/databricks-dolly-15k | CC-BY-SA-3.0 | benign instructions + context | everyday user prompts |
| alpaca_cleaned | https://huggingface.co/datasets/yahma/alpaca-cleaned | CC-BY-4.0 | benign instructions | everyday user prompts |
| squad_wikipedia | https://huggingface.co/datasets/rajpurkar/squad | CC-BY-SA-4.0 | Wikipedia paragraphs (benign documents) | stand-in for benign web/document content |

CC-BY-SA sources are share-alike: if we redistribute a derived dataset (Day 13), the dataset card must
credit them and use a compatible license for those rows.

## Skipped

| Source | License | Why skipped |
| --- | --- | --- |
| xTRam1/safe-guard-prompt-injection | none stated | unclear license (rule: skip) |
| imoxto/prompt_injection_cleaned_dataset-v2 | none stated | unclear license |
| tatsu-lab/alpaca | CC-BY-NC-4.0 | non-commercial; `yahma/alpaca-cleaned` (CC-BY-4.0) used instead |
| qualifire/prompt-injections-benchmark | CC-BY-NC-4.0, gated | non-commercial |
| allenai/wildjailbreak | ODC-BY, gated | gated access; jailbreak class already covered |
| BIPIA (GitHub) | not checked | indirect class covered by LLMail-Inject; revisit Day 13 if needed |
