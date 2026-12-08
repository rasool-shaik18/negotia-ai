# Negotia AI — Multi-Agent Negotiation Simulator

Negotia AI is a React + Vite frontend with a FastAPI backend for multi-agent negotiation sessions. It includes Simulation mode (AI vs AI) and Practice mode (human vs AI), three preset scenarios, an Orchestrator, Gemini-powered agent responses, and SQLite session storage.

## Features
- Vendor pricing, job offer, and project budget scenarios
- Scenario setup for mode, round limit, difficulty, and context
- Participant configuration and human-role selection in Practice mode
- Live negotiation arena with participant status, transcript, and offer messages
- Human actions: submit a message/offer, accept the latest proposal, or walk away
- FastAPI endpoints for starting sessions, advancing AI turns, submitting human moves, and ending sessions
- Offer-limit checks for AI and human numeric offers
- SQLite persistence for completed negotiation sessions

## Requirements
- Node.js 18 or newer and npm
- Python 3.10 or newer
- A Gemini API key for live AI responses

## 1. Configure Gemini
Create a file named `.env` in the repository root. Copy the example value from `llm_engine/.env.example` and replace the placeholder with your own key:

```env
GEMINI_API_KEY=your_key_here
```

Do not commit `.env` or share your API key.

## 2. Start the backend (Windows)
Open a terminal in the repository root:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
pip install -r llm_engine\requirements.txt
uvicorn backend.app:app --reload
```

The API runs at `http://127.0.0.1:8000`. Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

## 3. Start the frontend
Open a second terminal in the repository root:

```bash
npm install
npm run dev
```

Open the Vite URL printed in the terminal, usually `http://localhost:5173`.

## Practice Mode flow
1. Choose a scenario and select **Practice (Human vs AI)**.
2. Configure the participants and choose which participant you want to control.
3. Start the negotiation. AI participants take their turns until it is your selected participant's turn.
4. Enter an offer or response in the conversation box. You can also accept the latest proposal or walk away.
5. The backend checks that it is Practice mode, that the submitted participant owns the current turn, and that numeric offers stay within that participant's configured limits.

## Production frontend build
```bash
npm run build
npm run preview
```

The frontend reads the backend URL from `VITE_API_URL`. If it is not set, it uses `http://127.0.0.1:8000`.
