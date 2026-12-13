# Archive Release

**Divit Sharma · Applied AI and workflow engineering**

Archive Release is a local review desk for media handoffs. It ingests consent, rights, and master-verification notes, extracts cited findings, asks a second model role to challenge the recommendation, and records a human decision. Every completed stage survives restart in SQLite. The workflow is inspired by recording and metadata handoffs at Virginia Tech’s ICAT.

[Watch the 25-second demo](docs/demo.mp4) · [Read the technical report](docs/REPORT.md)

![Archive Release decision workspace](docs/workbench.png)

## Measured results

On 18 fictional test packets, the local Qwen adapter made five correct ready recommendations and three false-ready recommendations. The second model role did not change those decisions. The exact-match baseline made one correct ready recommendation and zero false-ready recommendations. Separately, the fault-injection experiment preserved the extraction checkpoint and committed one terminal decision in all 100 trials. The [report](docs/REPORT.md) documents the cases, errors, and limits.

## Run locally

Python 3.12 is the reference environment.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
uvicorn archive_release.app:create_app --factory --host 127.0.0.1
```

Open [127.0.0.1:8000](http://127.0.0.1:8000). Load the complete sample, save the case, extract and review the evidence, then confirm the three criteria and record an approval. Try the held sample to see how missing clearance prevents approval. The default **Exact-match demo** uses a deterministic baseline.

To enable the local language model, install [Ollama](https://ollama.com/download), serve it on 127.0.0.1:11434, and pull a local model with structured-output support. Use `OLLAMA_NO_CLOUD=1` on the Ollama server for local-only operation.

```sh
ollama pull qwen2.5:0.5b
ARCHIVE_MODEL=qwen2.5:0.5b uvicorn archive_release.app:create_app --factory --host 127.0.0.1
```

The model sees the notes entered into the case. Use fictional or authorized material. This single-operator workbench binds to loopback. Its decision is a local record. Distribution remains outside the application.

## Reproduce and inspect

```sh
python -m unittest discover -s tests -v
python -m archive_release.benchmark results/exact-match.json
python -m archive_release.recovery_benchmark results/recovery.json
ARCHIVE_MODEL=qwen2.5:0.5b python -m archive_release.benchmark results/qwen-0.5b.json
```

- [Technical report and benchmark](docs/REPORT.md)
- [Architecture, API, and failure behavior](docs/ARCHITECTURE.md)
- [Design decisions and related approaches](docs/DESIGN_RESEARCH.md)
- [Browser walkthrough and verification](docs/DEMO.md)
- [Benchmark input and expected decisions](archive_release/benchmark.py)
