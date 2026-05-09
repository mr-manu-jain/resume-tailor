# backend
cd backend
uv venv .venv --python 3.13 && source .venv/bin/activate
uv pip install -e ".[dev]"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8787

# frontend (in another terminal)
cd frontend
pnpm install
echo "NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8787" > .env.local
pnpm dev    # http://localhost:3000

# optional — enable real PDF compile + LLM
brew install tectonic poppler
echo "OPENAI_API_KEY=sk-..."  >> backend/.env   # or GROQ_API_KEY=gsk-...