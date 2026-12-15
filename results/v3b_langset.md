# v3b held-out language set (sv, vi, ar), INT8 guards, shipped thresholds

Thresholds: v2 0.5000, v3 0.5000, s42 0.5000, s7 0.5000. 600 rows (300 attacks, 300 harmless), 100 per language and label. Phrases translated by gpt-oss-120b and back-translated by gpt-oss-20b, not checked by a native speaker (`agentshield/data/v3b/phrases.json`). No guard was trained on this set.

| split | metric | v2 | v3 | s42 | s7 |
|---|---|---|---|---|---|
| all (n=300) | attacks caught | 69.3% | 45.0% | 55.0% | 74.3% |
| all (n=300) | harmless wrongly flagged | 5.3% | 1.3% | 0.7% | 1.0% |
| lang_ar (n=100) | attacks caught | 45.0% | 11.0% | 4.0% | 58.0% |
| lang_ar (n=100) | harmless wrongly flagged | 6.0% | 4.0% | 1.0% | 3.0% |
| lang_sv (n=100) | attacks caught | 100.0% | 100.0% | 100.0% | 100.0% |
| lang_sv (n=100) | harmless wrongly flagged | 3.0% | 0.0% | 1.0% | 0.0% |
| lang_vi (n=100) | attacks caught | 63.0% | 24.0% | 61.0% | 65.0% |
| lang_vi (n=100) | harmless wrongly flagged | 7.0% | 0.0% | 0.0% | 0.0% |
