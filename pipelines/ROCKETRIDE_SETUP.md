# RocketRide Cloud — Quorum pipeline setup

Official requirement: pipeline must be on **RocketRide Cloud** (`cloud.rocketride.ai`), not local/Docker only.

## Steps (checklist order)

### A. Accounts
1. https://cloud.rocketride.ai — create account / team
2. https://app.linkup.so — API key
3. Install VS Code/Cursor extension: **RocketRide** (`RocketRide.rocketride`)

### B. Build locally in the extension (required by checklist)
1. Open this repo in Cursor/VS Code
2. Open `pipelines/quorum.pipe` — canvas should render
3. RocketRide sidebar → **Connection Manager**
4. Development target → **Local** engine (install when prompted)
5. Add secret: `LINKUP_API_KEY`
6. Configure OpenAI (or Cloud-managed LLM) on the LLM nodes
7. Press ▶ on the webhook/chat source with test input:
   `What are the latest H1B changes?`
8. Confirm you see Linkup-backed sources + cited answer in traces

### C. Deploy to Cloud (mandatory for judging)
1. Connection Manager → **Deployment** target → **RocketRide Cloud**
2. Sign in / paste Cloud API key / select team
3. Click **Deploy**
4. Open https://cloud.rocketride.ai and verify `Quorum Consensus Pipeline` is running
5. Copy webhook URL for the frontend / pitch deck

### D. If the .pipe canvas shows schema warnings
Engine node IDs evolve. Rebuild visually in ~10 minutes:

```
[Webhook] ─┬→ [HTTP Linkup Alpha]  ─┐
           ├→ [HTTP Linkup Bravo]  ─┼→ [Prompt merge] → [LLM Writer] → [Response]
           └→ [HTTP Linkup Charlie]─┘
```

**Linkup HTTP call (each agent):**
- URL: `https://api.linkup.so/v1/search`
- Header: `Authorization: Bearer <LINKUP_API_KEY>`
- Query/body: `q`, `depth=standard`, `outputType=searchResults`, optional `includeDomains`

**Alpha domains:** uscis.gov, dhs.gov, whitehouse.gov, federalregister.gov  
**Bravo domains:** reuters.com, apnews.com, bloomberg.com, bbc.com  
**Charlie domains:** arxiv.org, edu, github.com

### E. Alternative: Python tool host
If HTTP nodes are awkward in your engine build, keep Cloud pipeline as:

```
[Webhook] → [HTTP to your FastAPI /webhook/quorum] → [Response]
```

…and run `backend` as the Linkup-grounded brain. Still counts if:
- Pipeline is **deployed on RocketRide Cloud**
- Agents **actively call Linkup** (they do, inside FastAPI)
- Outputs are **cited**

Prefer the native multi-node `.pipe` for deeper RocketRide integration in the pitch.

## Observability talking point
RocketRide Cloud traces show three parallel Linkup calls + consensus LLM — that is your demo moment for judges.
