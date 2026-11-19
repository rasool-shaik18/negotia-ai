# Negotia AI — Frontend Prototype

A React + Vite frontend prototype for a multi-agent negotiation simulator.

## Features
- Welcome / landing page
- Dashboard with local session history
- Vendor pricing, job offer and project budget templates
- Custom scenario draft builder (local demo heuristic; no LLM connection)
- Scenario setup: participant count, mode, rounds, difficulty and context
- Agent configuration: role, goal, constraints and personality
- 2D round-table negotiation arena with minimal participant avatars, speech bubbles and side transcript
- Demo outcome report with overview, concession analysis, participant performance and transcript tabs
- LocalStorage persistence for completed demo sessions

## Requirements
- Node.js 18+ (recommended)
- npm

## Run locally
```bash
npm install
npm run dev
```
Open the URL printed by Vite, usually http://localhost:5173.

## Production build
```bash
npm run build
npm run preview
```

## Important demo limitation
This is a frontend-only prototype. Negotiation messages and report analytics are sample/scripted demo behaviour. It does not connect to a backend, database server, or LLM API. Custom scenario drafting uses a simple local placeholder and should be replaced with an API integration in a later milestone.
