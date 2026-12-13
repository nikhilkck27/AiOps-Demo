# Incident Copilot

A local, reproducible lab for an **on-call incident assistant**: an LLM-based agent that investigates Kubernetes alerts using live metrics and cluster state, grounds its reasoning in runbooks, and requires human approval before any state-changing action.

> **Scope:** This is a learning lab that runs entirely on a laptop with simulated incidents. It is not a production system. The goal was to understand how to build, ground, evaluate and safely operate an LLM agent on top of a real observability stack.

## What it does

An alert fires → the agent retrieves the matching runbook → it calls read-only tools to check live cluster state → it proposes a likely cause and a first check. Any action that would change the cluster (e.g. restarting a deployment) stops for human approval.

```
  ┌──────────────── kind cluster (Terraform) ────────────────┐
  │  podinfo (demo app) ──metrics──► Prometheus / Grafana     │
  │         ▲                                   │             │
  │         │ kubectl / PromQL (read-only)      │             │
  │    ┌────┴──────────── Agent ────────────────┘             │
  │    │  retrieval (runbooks) + tool-calling loop            │
  │    │  read-only tools run freely; writes need approval    │
  │    └──────────────────┬───────────────────────────────────┘
  └───────────────────────┼──────────────────────────────────┘
                          ▼
              Ollama (local LLM) + nomic-embed-text
```

## Stack

- **Infrastructure:** kind (single-node Kubernetes), provisioned with Terraform
- **Observability:** kube-prometheus-stack (Prometheus, Grafana, Alertmanager)
- **Demo workload:** podinfo, with endpoints to simulate errors, latency and crashes
- **LLM:** Ollama running `llama3.2:3b` locally; `nomic-embed-text` for embeddings
- **Language:** Python (standard library only, no framework)

## Repository layout

| Path | Contents |
| --- | --- |
| `infra/` | Terraform: kind cluster (`main.tf`) and Helm releases (`helm.tf`) |
| `lab/` | PrometheusRules for the simulated incidents |
| `docs/runbooks/` | Runbooks the agent retrieves: error rate, latency, crash loop |
| `copilot/summarize.py` | Alert → structured LLM summary |
| `copilot/retrieve.py` | Runbook embedding + similarity retrieval, with an eval mode |
| `copilot/investigate.py` | Retrieval + grounded LLM summary (RAG) |
| `copilot/agent.py` | Tool-calling agent loop with a human-approval gate |

## Running it

Prerequisites: Docker/Colima, kind, kubectl, helm, Terraform, and Ollama.

```bash
# 1. Pull the models
ollama pull llama3.2:3b
ollama pull nomic-embed-text

# 2. Build the cluster and monitoring stack
cd infra && terraform init && terraform apply
export KUBECONFIG=~/.kube/copilot-lab.config

# 3. Load the alert rules
kubectl apply -f ../lab/alerts-podinfo.yaml

# 4. Run the agent (from the repo root)
cd ..
python3 copilot/agent.py

# Demonstrate the human-approval gate directly
python3 copilot/agent.py --test-gate
```

Simulate incidents by port-forwarding podinfo (`kubectl port-forward -n demo svc/podinfo 9898:9898`) and hitting `/status/500` (errors), `/delay/3` (latency) or `/panic` (crash).

## Design decisions

- **Read vs. write safety boundary.** Read-only tools (get resources, PromQL queries) run without asking. Any state-changing tool (restart) stops for explicit human approval. The approval check runs *before* the action — a guard that runs after is no guard.
- **Step cap on the agent loop** prevents a model from looping forever.
- **Retrieval grounds the model in local runbooks** rather than its general training, so answers reflect this environment.
- **An evaluation set with labelled queries** measures retrieval accuracy (top-1 / top-3) instead of relying on spot checks.

## What I learned

- **An empty graph is ambiguous** — "no errors" and "no data" look identical. Alert on `up == 0` so silent scrape failures still page.
- **Percentiles can hide problems.** A p95 ignores the slowest 5%; a small group of slow requests inside heavy healthy traffic only showed up at p99. Histogram percentiles are estimates shaped by bucket boundaries.
- **RAG quality is mostly content quality.** Improving one runbook's wording moved retrieval accuracy from 7/10 to 8/10 top-1, with no change to the model or code.
- **Tool-interface design mattered more than model size.** A small model misread raw JSON tool output but reasoned correctly once the tool returned an interpreted sentence.
- **Small local models call tools reliably but reason over results unreliably** — a reason to route diagnosis to a stronger model and keep a human in the loop for actions.

## Status and next steps

Built: lab, alerts, runbooks, LLM summarizer, RAG retrieval with evaluation, and a tool-calling agent with a human-approval gate.

Planned: a PromQL read-only tool, a prompt-injection test, request tracing and cost/latency metrics, and an LLM gateway for routing and quotas.
