# Source Relay

Source Relay helps a library worker explain a decision about a reservation or a loan. The decision record shows the rule applied, the passage it came from, and the handoff between intake, policy, and review. A librarian can publish a revised policy and replay the same request without replacing the original decision record.

Built for [ContextCon’s Show Your Work challenge](https://www.hackerearth.com/community/challenges/hackathon/contextcon-remember-everything/). Both branches, their policies, and all sample requests are fictional. The app records recommendations in the demo and has no connection to a library system.

[Watch the 52-second demo](https://youtu.be/XNJrnruNsCs).

## Run locally

You need Python 3.9 or newer, a current [llama.cpp release](https://github.com/ggml-org/llama.cpp/releases) with the `llama-server` command, and [Meko 1.20261215.0](https://github.com/yugabyte/meko/releases/tag/meko-v1.20261215.0). Download the Meko archive for your OS and CPU, verify its checksum against the release’s `SHA256SUMS`, and extract it. The tested setup used the official Darwin arm64 build.

In the first terminal, start Meko using a fresh, short data path. Keep this terminal open.

```sh
export relay_meko_dir="$(mktemp -d /tmp/source-relay.XXXXXX)"
printf 'Meko demo data directory: %s\n' "$relay_meko_dir"
/path/to/meko/bin/meko serve --port 7792 --data-dir "$relay_meko_dir"
```

In a second terminal, start the model. The quantized model download is about 1 GB.

```sh
mkdir -p .runtime
curl --fail --location --output .runtime/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf
llama-server --host 127.0.0.1 --port 7793 \
  --model .runtime/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  --alias source-relay-intake --ctx-size 2048 --no-webui
```

In a third terminal, from the repository root, use the data directory printed in the first terminal. Meko's default datapack is sufficient for a fresh local installation. Keep the local token in your environment.

```sh
export relay_meko_dir='/tmp/source-relay.REPLACE_ME'
export RELAY_MEKO_TOKEN="$(/path/to/meko/bin/meko token --json --data-dir "$relay_meko_dir" |
  python3 -c 'import json, sys; print(json.load(sys.stdin)["token"])')"
export RELAY_STATE_PATH="$relay_meko_dir/relay-state.json"
python3 relay.py seed
python3 serve.py
```

Policy seeding waits for the local Meko context engine to be ready before uploading. If the engine fails to start, run `/path/to/meko/bin/meko status --verbose --data-dir "$relay_meko_dir"` to inspect its status.

Open http://127.0.0.1:8897 and click **Run request** with sample L01 selected. The candidate qualifies for a 3-day extension under Birch revision 1. Expand **View cited policy passage** to see the source. Click **Index Birch revision 2**, then **Replay with latest policy**. The replay shows a 5-day extension and links to the original decision. Use **Saved decisions** to reopen either run. **Download printable audit** creates a standalone HTML report that opens offline. A replay export includes both decisions and their evidence. **Download audit JSON** retrieves the stored report and the current run's three saved conversation turns with message IDs and timestamps. Both exports verify the handoffs and the prior-run link against the Meko conversations.

## How the decision is recorded

| Stage | What runs | What the record contains |
| --- | --- | --- |
| Intake | Qwen 2.5 classifies a request into one of four intents. | Original request, classified intent, prompt tokens, and the Meko conversation ID. |
| Policy | An agent searches the Meko knowledge base and applies the latest retrieved revision for the selected branch. | Retrieved document and chunk IDs, source passage, decision, and reason. |
| Review | A separate agent retrieves the policy in a new Meko conversation and reevaluates the same facts. | Review outcome and its retrieved candidates. A disagreement goes to staff. |
| Audit and replay | The app writes a JSON report to Meko with `artifact_put` and retrieves it with `artifact_get`. | Input facts, agent conversation IDs, cited revision, and a link to the earlier run when replayed. |

The rule logic is deterministic after intake. It checks expiry, another patron waiting, and prior extensions or renewals against the cited branch policy. A policy correction adds a new knowledge-base document and writes a publication note to Meko memory. The model receives the case text and fixed intent instructions. Policy and review retrieve their own evidence from the shared datapack.

The demo uses the standalone local Meko runtime and its storage. The build was tested with local Meko and local Qwen. The local app state indexes run IDs and Meko artifacts. Reports include decisions and supporting evidence.

## Evidence

Run `python3 benchmark.py` before publishing Birch revision 2. To repeat the benchmark after a demo or previous benchmark, start Meko with a fresh data directory and set a fresh `RELAY_STATE_PATH`. The benchmark seeds the original policies, exercises all 12 checked-in fixtures, retrieves each report and its recorded turns from Meko, verifies the handoffs and checks that replay preserves the original decision.

[Run results](results.json) record 12 of 12 expected fixture outcomes. The recorded replay changed Birch revision 1’s 3-day extension to revision 2’s 5-day extension. All original and replayed requests are synthetic. The classifier prompt was adjusted using these fixtures, so this is a functional fixture check. Refer to staff on retrieval disagreement or when the rules call for manual handling.

The app uses [Meko](https://github.com/yugabyte/meko), [llama.cpp](https://github.com/ggml-org/llama.cpp), and [Qwen 2.5 1.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF). The Meko binaries and model weights are downloaded separately.
