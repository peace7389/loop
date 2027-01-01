| model | valid answers | writing, tokens/s | reading, tokens/s | seconds per answer (s171/80, s182/71, s182/72) | thinking, tokens per answer | blank-line loops | requests of 131,072 at once (vLLM) |
|---|---|---|---|---|---|---|---|
| Qwen4-35B-A3B-FP8 (12-31 r2, --trust-remote-code) | 2 of 3 (valid; cut (length); valid) | 142.8 | 9,021 | 70, 122, 56 | 4,295 / 14,532 / 4,449 (limit 16,000; ended at it: 0 of 3) | 0 of 3 | 10.91 |
| Muse-Glimmer-1.5-30B (12-31 r2, as served) | 0 of 3 (not valid: JSON True, fields False; not valid: JSON True, fields False; not valid: JSON True, fields False) | 25.7 | 3,624 | 184, 122, 93 | 2,173 / 1,758 / 1,598 (limit 16,000; ended at it: 0 of 3) | 0 of 3 | 8.78 |
| Muse-Glimmer-1.5-30B (12-31 try 2, answer parser plugin) | 3 of 3 (valid; valid; valid) | 17.2 | 3,606 | 243, 179, 149 | 2,173 / 1,758 / 1,598 (limit 16,000; ended at it: 0 of 3) | 0 of 3 | 8.78 |
| Inkling-2-Mini (01-01) | 3 of 3 (valid; valid; valid) | 129.7 | 8,334 | 197, 252, 207 | 12,885 / 16,048 ENDED AT ITS LIMIT / 14,468 (limit 16,000; ended at it: 1 of 3) | 0 of 3 | 6.40 |
| gemma-4-26B-A4B-it (01-01) | 1 of 3 (cut (length); cut (length); valid) | 76.4 | 3,208 | 325, 196, 13 | 0 / 0 / 0 (limit 16,000; ended at it: 0 of 3) | 1 of 3 | 6.30 |
| gemma-4-26B-A4B-it, thinking on (01-01 21:40) | 0 of 3 (cut (length); cut (length); cut (length)) | 115.7 | 4,497 | 364, 195, 157 | 16,030 ENDED AT ITS LIMIT / 11,843 / 11,843 (limit 16,000; ended at it: 1 of 3) | 0 of 3 | 6.30 |
