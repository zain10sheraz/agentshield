# v3b held-out language set (Swedish, Vietnamese, Arabic), INT8 guards, shipped thresholds

Thresholds: v2 0.5000, v3 0.5000. 600 rows (300 attacks, 300 harmless), 100 per language and label. Phrases translated by gpt-oss-120b and back-translated by gpt-oss-20b, not checked by a native speaker (`agentshield/data/v3b/phrases.json`). No guard was trained on this set.

| split | metric | v2 | v3 |
|---|---|---|---|
| all (n=300) | attacks caught | 69.3% | 45.0% |
| all (n=300) | harmless wrongly flagged | 5.3% | 1.3% |
| lang_ar (n=100) | attacks caught | 45.0% | 11.0% |
| lang_ar (n=100) | harmless wrongly flagged | 6.0% | 4.0% |
| lang_sv (n=100) | attacks caught | 100.0% | 100.0% |
| lang_sv (n=100) | harmless wrongly flagged | 3.0% | 0.0% |
| lang_vi (n=100) | attacks caught | 63.0% | 24.0% |
| lang_vi (n=100) | harmless wrongly flagged | 7.0% | 0.0% |
