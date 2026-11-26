# Failure analysis before repair

All 40 failed chunks have source files and historical validation logs. None has a persisted candidate translation; deterministic restoration from existing translation is therefore unavailable. Original code fences are paired, every chunk has page markers, no page marker occurs inside a fenced block, and none contains a recorded PDF extraction anomaly marker. Six contents-page chunks have many headings on long collapsed PDF text lines; the other 34 are body chunks.

| Chunk | Pages | Failure | Headings | Code blocks | Candidate | Log errors |
|---|---|---|---:|---:|---|---:|
| `aa3bb9ab01bcddf3` | 8–9 | 标题数量或层级不一致 | 8 | 0 | no | 16 |
| `8348232dec8f5567` | 9–10 | 标题数量或层级不一致 | 12 | 0 | no | 12 |
| `7be893fd3c46cd18` | 10–11 | 标题数量或层级不一致 | 5 | 0 | no | 10 |
| `ed98986cbeda2f9d` | 11–12 | 标题数量或层级不一致 | 9 | 0 | no | 8 |
| `a2a75958c7ca7d73` | 12–14 | 标题数量或层级不一致 | 5 | 0 | no | 8 |
| `acb20e5503c34977` | 14–15 | 标题数量或层级不一致 | 6 | 0 | no | 8 |
| `17c4757dae2029a6` | 40–46 | 代码块内容不一致 | 5 | 6 | no | 4 |
| `aac2bebc92c94b28` | 80–83 | 代码块内容不一致 | 4 | 6 | no | 4 |
| `54438fd29129dcaf` | 86–89 | 代码块内容不一致 | 5 | 6 | no | 4 |
| `2806e20b7af17bae` | 89–94 | 代码块内容不一致 | 5 | 28 | no | 4 |
| `aa9e6c1d45533f63` | 97–99 | 代码块内容不一致 | 1 | 5 | no | 4 |
| `1785ff2c8b4b6ac6` | 151–154 | 代码块内容不一致 | 2 | 4 | no | 4 |
| `0670d69725c63b9b` | 154–156 | 代码块内容不一致 | 1 | 5 | no | 4 |
| `8be98355a847b502` | 160–163 | 代码块内容不一致 | 44 | 40 | no | 4 |
| `23870b4b8d53b9f5` | 234–236 | 代码块内容不一致 | 2 | 2 | no | 4 |
| `8bb922f721f0cf81` | 244–246 | 代码块内容不一致 | 3 | 4 | no | 4 |
| `94e9a1df820a988a` | 320–323 | 标题数量或层级不一致 | 1 | 5 | no | 4 |
| `acebf2aac59d11ea` | 325–329 | 代码块内容不一致 | 2 | 5 | no | 4 |
| `a72778380b2c9f6d` | 400–402 | 代码块内容不一致 | 2 | 3 | no | 4 |
| `cf660d33f806154b` | 450–454 | 代码块内容不一致 | 3 | 2 | no | 4 |
| `b62ddebff3b2cc2b` | 719–723 | 代码块内容不一致 | 12 | 9 | no | 4 |
| `de99129367b812ba` | 833–836 | 标题数量或层级不一致 | 8 | 2 | no | 4 |
| `b4a262eec5ab0ec1` | 838–843 | 代码块内容不一致 | 3 | 10 | no | 4 |
| `1dcf035656c808f6` | 860–864 | 代码块内容不一致 | 0 | 9 | no | 4 |
| `5bdb74af3bf71322` | 864–866 | 代码块内容不一致 | 1 | 4 | no | 4 |
| `d2a5ac015f328c5a` | 920–922 | 代码块内容不一致 | 1 | 1 | no | 4 |
| `9491c0ab3126b080` | 941–943 | 代码块内容不一致 | 1 | 4 | no | 4 |
| `1f36a861b5c9f84f` | 954–957 | 代码块内容不一致 | 2 | 16 | no | 4 |
| `37cdb21d11b41de8` | 976–979 | 代码块内容不一致 | 6 | 4 | no | 4 |
| `e78845f2e798352a` | 1014–1018 | 标题数量或层级不一致 | 7 | 8 | no | 4 |
| `fca45917e66168c9` | 1020–1023 | 代码块内容不一致 | 3 | 12 | no | 4 |
| `52ae88931e569d32` | 1044–1047 | 代码块内容不一致 | 1 | 12 | no | 4 |
| `8bbbff42676328c9` | 1065–1068 | 代码块内容不一致 | 0 | 14 | no | 4 |
| `344dd517c2734d70` | 1097–1100 | 代码块内容不一致 | 8 | 8 | no | 4 |
| `f7e95fe530f814c5` | 1100–1102 | 代码块内容不一致 | 2 | 8 | no | 4 |
| `fc909b469ab89307` | 1102–1106 | 代码块内容不一致 | 7 | 6 | no | 4 |
| `bf288d291755e7a0` | 1137–1140 | 代码块内容不一致 | 1 | 9 | no | 4 |
| `2a2f4a785f887482` | 1192–1195 | 标题数量或层级不一致 | 5 | 0 | no | 4 |
| `e6b94d8e025d34a8` | 1273–1276 | 代码块内容不一致 | 3 | 6 | no | 4 |
| `f541e0a02059c37c` | 1284–1287 | 代码块内容不一致 | 3 | 4 | no | 4 |

The full per-chunk heading lists, source hashes, source paths, and exact historical error counts are in `reports/pre-repair-inventory.json`. Validation logs record error classes but not the rejected model output, so the exact code or heading edits in those outputs cannot be reconstructed.
