# Simple Goal Execution Engine

A multi-stage AI pipeline that converts a natural language goal into a structured 4-week execution plan with weekly milestones and actionable tasks.

## How to Run

**1. Clone the repo**
```
git clone https://github.com/YOUR_USERNAME/goal-execution-engine
cd goal-execution-engine
```

**2. Create a virtual environment**
```
python -m venv venv
venv\Scripts\activate
```

**3. Install dependencies**
```
pip install google-genai python-dotenv
```

**4. Add your API key**

Get Gemini API key then:
```
cp .env.example .env
```
Open `.env` and paste your key.

**5. Run**
```
python goal_execution.py
```

Output is saved to `execution_plan.json`.

## Try a different goal

At the bottom of `goal_execution.py`, change this line:
```python
goal_input = "I want to lose 10 pounds in 4 weeks while working a full-time job."
```
to any goal you want then run again.