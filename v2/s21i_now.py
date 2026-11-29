"""Stage 21i, the page (2026-11-29, found on the live page right after v2.4): the time of a running session read 31 min where it had run 35.
"Now" was the newest record the page shows plus how long the ledger file had not changed (EV.liveAge); but the file's newest line can be a
draft, which the page does not show, so "now" fell short by the time since the newest shown record. The ledger's own last line's time is kept
with the file's age (EV.live.head.lastTs), and "now" counts from it."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from patchlib import sub, done
L = "viewer/evidence_live.js"
sub(L, "age: H('Date') && H('Last-Modified') ? Math.max(0, new Date(H('Date')) - new Date(H('Last-Modified'))) : null, at: performance.now() };",
       "age: H('Date') && H('Last-Modified') ? Math.max(0, new Date(H('Date')) - new Date(H('Last-Modified'))) : null, at: performance.now(), lastTs: (/\"ts\":\\s*\"([^\"]+)\"/.exec(text.trimEnd().split('\\n').pop() || '') || [])[1] || null };",
       "(page) the time of the ledger's last line, beside its age")
sub(L, "now = lv && age != null ? last + age : null,",
       "lt = EV.live && EV.live.head && EV.live.head.lastTs ? t(EV.live.head.lastTs) : NaN, now = lv && age != null ? (Number.isFinite(lt) ? Math.max(last, lt) : last) + age : null,",
       "(page) now: from the ledger's last line, a draft too")
done("stage21i_now", "stage 21i, the page (2026-11-29): a running session's time counts from the ledger's last line")
