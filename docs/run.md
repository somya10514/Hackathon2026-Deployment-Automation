# How to run

Open **two terminals** in the project root.

## Terminal 1: backend API (Python)
```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn api:app --app-dir backend --port 8000 --reload
```
API docs: http://127.0.0.1:8000/docs

## Terminal 2: dashboard (React)
```powershell
cd frontend
npm install        # first time only
npm run dev
```
Open http://localhost:5173

(If `npm` is not found in a new terminal: `fnm env --use-on-cd --shell powershell | Out-String | Invoke-Expression`)

## Demo flow
1. Click **Reset demo** (puts v1.0 in DEV).
2. **New deployment**: choose v1.1 -> DEV, submit. Approve in **Approvals** (happy path).
3. Request v1.2 -> DEV (the broken one), approve. The checks fail and the AI proposes a rollback.
4. Click **Approve rollback**. Open **History** to see the audit trail and the Word report.

## No UI? Run all scenarios in the console
```powershell
python backend/demo.py
```

## Optional: Amethyst
Copy `.env.example` to `.env`, fill it in, then `python backend/test_llm.py`.
Without it, the app uses the built-in rule-based risk and rollback advice.
