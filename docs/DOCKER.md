# The Docker image

`ghcr.io/peace7389/loop` holds the harness (the page, the agents' loop, the checks) and its three simulators, ready to run. GitHub builds it
from this repository (`Dockerfile`, `.github/workflows/docker.yml`) on every push to `main` that changes what it holds, and pushes it only
when two checks pass inside it:

- the simulators give the stored results: one stored simulation of each kind (RDMA network, network from a description, two hosts) is
  run again and every file compared with the stored copy (`docker/smoke.py`);
- the instrument sandbox stops every program written to break it (`checks/instruments/sandbox_check.py`).

Tags: `latest` and the commit (`ghcr.io/peace7389/loop:56ef123`, say).

## What is inside, what stays outside

Inside, built from public sources only: ns-3.49 (stock) with `scratch/two-hosts` and `scratch/net`; ns-3.43 (stock) with `rdma-sim/`
(Jakob Krebs' RDMA model and our changes); the harness, the page, the briefs and `checks/`.

Outside:
- **The models.** The researcher's model is called at `http://127.0.0.1:18000/v1` (an OpenAI-style server such as vLLM); the supervisor
  can go through OpenRouter. Neither is in the image.
- **Keys.** The OpenRouter key is given when the container starts (`-e OPENROUTER_API_KEY`); it is never in the image.
- **Sessions.** The image starts with none. Mount a folder at `/home/loop/project/sessions` to keep them (or a checkout's `sessions/` to see
  the past ones).
- **People's access links and visits** (`checks/access.json`, `people.jsonl`, `visits.jsonl`): not in git, not in the image.

## Running it

```
docker pull ghcr.io/peace7389/loop:latest
docker run --rm --network host \
    -e OPENROUTER_API_KEY \
    -v loop-sessions:/home/loop/project/sessions \
    ghcr.io/peace7389/loop:latest
```

Then open `http://127.0.0.1:8600/viewer/` on that machine (from another computer: the SSH tunnel, as in the README).

- **`--network host`** is needed. The page treats a request from `127.0.0.1` as its owner's, and answers a request from the network only to
  look; with `-p 8600:8600` every request arrives from Docker's own network and the page would only let you look. And the model server at
  `127.0.0.1:18000` is the machine's, not the container's.
- `-v loop-sessions:...` keeps the sessions in a Docker volume. A folder of your own works as well (`-v ~/loop-sessions:...`); the
  container runs as user 1000, so that folder must be writable by user 1000.
- Another port: add `python3 harness/control.py --port 8700` at the end.

## Limits

- **Processor.** Built for x86-64-v3 (AVX2 and FMA: any x86 server or PC since about 2015). It does not run natively on an ARM machine
  (an Apple-silicon Mac would emulate it, slowly). The lab machine builds for its own processor (`-march=native`); `docker/smoke.py`
  is what shows that the image's simulators give the same files.
- **Instruments** (model-written measuring code) need the kernel's Landlock (Linux 6.7 or later) and seccomp inside the container;
  without them an instrument is refused, not run unprotected. The sandbox check on GitHub shows whether they hold there.
- **Licences.** ns-3 and the RDMA model are under GPL-2.0-only. Their source is the two stock releases (tags `ns-3.49` and `ns-3.43` of
  gitlab.com/nsnam/ns-3-dev) and the files of this repository.
