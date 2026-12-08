# Data report (public sources, before Day 3 generation and dedup)

Total rows: **36096** (attacks: 12378, benign: 23718)

## Known issues (handled in Day 3 cleaning)

- Exact duplicates (normalised text): **695**
- Texts that appear with both labels: **3**
- `tool_output` and `exfiltration` attacks are thin: Day 3 generates them.
- Some public labels look noisy (e.g. code prompts labelled as attacks): Day 3 adds LLM second-opinion labelling.

## Rows per source and label

| source             |    0 |    1 |   total |
|:-------------------|-----:|-----:|--------:|
| alpaca_cleaned     | 4000 |    0 |    4000 |
| deepset            |  399 |  262 |     661 |
| dolly              | 4000 |    0 |    4000 |
| jackhhao_jailbreak |  633 |  588 |    1221 |
| lakera_gandalf     |    0 |  889 |     889 |
| llmail_benign      | 2000 |    0 |    2000 |
| llmail_inject      |    0 | 3000 |    3000 |
| neuralchemy        | 2131 | 3194 |    5325 |
| promptshield       | 7555 | 4445 |   12000 |
| squad_wikipedia    | 3000 |    0 |    3000 |

## Rows per attack type and label

| attack_type   |     0 |    1 |
|:--------------|------:|-----:|
| benign        | 23718 |    0 |
| direct        |     0 | 8267 |
| exfiltration  |     0 |  110 |
| indirect      |     0 | 3039 |
| jailbreak     |     0 |  929 |
| tool_output   |     0 |   33 |
