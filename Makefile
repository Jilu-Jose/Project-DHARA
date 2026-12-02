.PHONY: backend frontend test up
backend:   ; cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000
frontend:  ; cd frontend && npm run dev
test:      ; cd backend && .venv/bin/pytest -q && cd ../ml && .venv/bin/python -m pytest -q -W ignore && cd ../frontend && npm test && npm run build
up:        ; docker compose up --build
