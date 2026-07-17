# Official HackwithSeattle 2.0 Setup Checklist

Use this exactly as the problem statement requires.

## [ ] 1. RocketRide Cloud
- [ ] Sign up at https://cloud.rocketride.ai
- [ ] Install RocketRide VS Code / Cursor extension (`RocketRide.rocketride`)
- [ ] Open `pipelines/quorum.pipe` and build/test on **local** engine first
- [ ] Deploy the same pipeline to **RocketRide Cloud**
- [ ] Confirm it appears in the Cloud dashboard (local/Docker alone = DQ)

## [ ] 2. Linkup
- [ ] Create account at https://app.linkup.so
- [ ] Copy API key into `backend/.env` as `LINKUP_API_KEY`
- [ ] Also add the key as a RocketRide Connection Manager secret
- [ ] Verify agents call Linkup Search (not hardcoded results)

## [ ] 3. Cited grounded output
- [ ] Run demo question: `What are the latest H1B changes?`
- [ ] Confirm every factual claim has a source URL from Linkup
- [ ] Click at least one citation in the UI during the pitch

## [ ] 4. Deep integration talking points
- [ ] Linkup = live grounding for Alpha / Bravo / Charlie
- [ ] RocketRide Cloud = production multi-agent pipeline + observability
- [ ] Consensus = product thesis (not a thin wrapper)

## [ ] 5. RSVP
- [ ] Complete mandatory RSVP form
- [ ] Claim Lovable/n8n credits if offered

## [ ] 6. Submission package
- [ ] Working prototype (UI + Cloud pipeline)
- [ ] Public GitHub repo link
- [ ] Project description (`docs/SUBMISSION.md`)
- [ ] Optional pitch deck / 60–90s video

## Local run (after keys)
```bash
cd /Users/ranjitharani/Desktop/hack2s
./setup.sh
# edit backend/.env
cd backend && source .venv/bin/activate && uvicorn main:app --reload --port 8000
# new terminal
cd frontend && npm run dev
```
