---
date: 2026-12-15
---

# Signed-in Bonsai latency in Open WebUI

The same short cat haiku prompt was submitted in a new chat. On December 14 the title call took 6.49 s immediately before the main request. Main prefill took 20.801 s for 5,827 tokens and decode took 13.583 s for 270 tokens at 19.80 tok/s. On December 15 the browser showed the poem, local title and suggested follow-ups. WebUI accepted the request at 10:11:32.487 Pacific. The worker started at 10:11:32.721 and finished at 10:11:35.265. It evaluated 20 tokens in 1.315 s and generated 26 in 1.228 s at 20.35 tok/s. The server-side time to the first token was about 1.55 s from WebUI acceptance. Browser paint latency was not instrumented. The output is a short sample. Most of the improvement came from removing work.
