# Day 2 — Public data

## What we built
A reproducible pipeline (`dvc repro fetch`) that downloads 10 public datasets, maps each with a small function to one schema (`text, label, attack_type, source, split`), caps each source, and writes `data/public.parquet` plus a report. `data/SOURCES.md` records every license and why sources were skipped.

## Why this design
- **One mapper per source** keeps the messy part (each dataset has different column names and label meanings) isolated and unit-tested. Everything after this stage sees one clean schema.
- **`source` is kept on every row** because Day 3 holds out a whole source (Lakera Gandalf) as the out-of-distribution test: the model never sees that style in training, so the OOD score shows how well it generalises.
- **Per-source caps** stop one large dataset (PromptShield, 42k rows) from teaching the model that dataset's quirks.
- **DVC** tracks the data file by hash so git stays small and anyone can rebuild the same data.

## Trade-off
Public labels are noisy and uneven (attack types are lopsided, some labels are wrong). We accept that now and fix it on Day 3 with LLM second-opinion labelling and generated data, rather than hand-cleaning 36k rows.

## Interview questions
1. **Why check licenses?** A model trained on non-commercial data can't be used commercially, and share-alike data affects how the derived dataset can be published. We skipped CC-BY-NC and unlicensed sets.
2. **Why hold out a whole source instead of random rows?** Random rows from the same source share style, so test scores look better than real-world performance. Holding out a source measures generalisation to unseen attack styles.
