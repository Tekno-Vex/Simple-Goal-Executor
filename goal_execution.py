"""
Architecture (4-stage pipeline):
  Stage 1 — GoalParser:       Raw text -> goal object
  Stage 2 — MilestoneBuilder: goal object -> 4 weekly milestones
  Stage 3 — TaskExpander:     Each milestone -> actionable tasks (4 calls)
  Stage 4 — SafetyValidator:  Full plan -> quality gate + improvement suggestions
"""

import json
import re
import os
from google import genai
from dotenv import load_dotenv

# CONFIG
# Using a free Gemini API key at: https://aistudio.google.com/, loaded from a .env
load_dotenv()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise ValueError("No GEMINI_API_KEY found. Copy .env.example to .env and add your key.")

client = genai.Client(api_key=GEMINI_API_KEY)

# PROMPTS

GOAL_PARSER_PROMPT = """You are a goal-structuring AI. Your job is to take a raw, natural-language goal and return a clean structured goal object.

Rules:
- Extract the core desired outcome
- Identify any constraints (time, lifestyle, resources)
- Quantify the goal if numbers are mentioned
- Flag if the goal is realistic within the given timeframe (be honest)
- Return ONLY valid JSON: no markdown, no backticks, no preamble

Output schema:
{
  "goal_title": "short title",
  "goal_description": "1-2 sentence elaboration",
  "target_metric": "what success looks like, measurable",
  "timeframe_weeks": 4,
  "constraints": ["list of real-world constraints mentioned"],
  "feasibility": "high | medium | low",
  "feasibility_note": "brief honest note on why"
}"""

MILESTONE_BUILDER_PROMPT = """You are a weekly milestone planner. Given a structured goal, produce exactly 4 weekly milestones that form a logical progression toward the end goal.

Rules:
- Each milestone must be a concrete, measurable checkpoint
- Progress must be realistic, not a straight-line ramp
- Week 1 is always about foundation/habit formation, not big results
- Each milestone should build on the previous one
- Return ONLY valid JSON: no markdown, no backticks, no preamble

Output schema:
{
  "milestones": [
    {
      "week": 1,
      "title": "short title",
      "target": "specific measurable outcome for this week",
      "focus_area": "what category of effort (e.g. nutrition, habit, exercise)",
      "success_criteria": "how user knows they hit this milestone"
    }
  ]
}"""

TASK_EXPANDER_PROMPT = """You are a task execution AI. Given one weekly milestone, generate a set of specific, actionable daily/weekly tasks a real person can execute, especially someone with a full-time job.

Rules:
- Tasks must be concrete (no vague suggestions like "eat healthy")
- Include timing/frequency (e.g. "Mon/Wed/Fri, 7am, 30 min")
- Account for the user's lifestyle constraints passed in below
- Tasks should collectively achieve the milestone
- Each task needs an estimated time commitment
- Return ONLY valid JSON: no markdown, no backticks, no preamble

Output schema:
{
  "week": <int>,
  "tasks": [
    {
      "task_id": "w1_t1",
      "title": "short task name",
      "description": "exactly what to do",
      "frequency": "daily | 3x/week | weekends | etc.",
      "time_of_day": "morning | evening | lunch | flexible",
      "duration_minutes": <int>,
      "category": "nutrition | exercise | tracking | mindset | planning",
      "why_it_matters": "one sentence connecting this to the milestone"
    }
  ]
}"""

VALIDATOR_PROMPT = """You are a quality-control AI reviewing a goal execution plan. Check the full plan for:
1. Vague tasks (flag any task that does not say EXACTLY what to do)
2. Unrealistic time commitments (e.g. 3 hours/day for someone with a full-time job)
3. Missing logical steps (big jumps between milestones)
4. Internal inconsistencies

Return ONLY valid JSON: no markdown, no backticks, no preamble:
{
  "passes": true,
  "issues": [],
  "overall_quality": "high | medium | low",
  "suggestions": ["up to 3 improvement suggestions"]
}"""

# CORE API

def call_gemini(system_prompt: str, user_message: str) -> dict:
    """
    Single-turn Gemini call for system + user prompt. Handles response parsing and markdown stripping.
    """
    full_prompt = f"{system_prompt}\n\n---\n\n{user_message}"
    response = client.models.generate_content(model="gemini-2.5-flash", contents=full_prompt)
    raw = response.text.strip()

    # Strip markdown code fences if model wraps output despite instructions
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.MULTILINE)
    raw = re.sub(r"\s*```$", "", raw, flags=re.MULTILINE)
    raw = raw.strip()

    return json.loads(raw)


# PIPELINE

def parse_goal(raw_goal: str) -> dict:
    """Stage 1: natural language into a structured goal object."""
    print("GoalParser running...")
    return call_gemini(GOAL_PARSER_PROMPT, f"Raw goal: {raw_goal}")


def build_milestones(structured_goal: dict) -> list:
    """Stage 2: Generate 4 weekly milestones from the structured goal."""
    print("MilestoneBuilder running...")
    result = call_gemini(
        MILESTONE_BUILDER_PROMPT,
        f"Structured goal:\n{json.dumps(structured_goal, indent=2)}"
    )
    return result["milestones"]


def expand_tasks(milestone: dict, constraints: list) -> list:
    """Stage 3: Expand a single milestone into actionable tasks."""
    result = call_gemini(
        TASK_EXPANDER_PROMPT,
        f"Milestone:\n{json.dumps(milestone, indent=2)}\n\nUser constraints: {constraints}"
    )
    return result["tasks"]


def validate_plan(full_plan: dict) -> dict:
    """Stage 4 (Safety Gate): Quality-check the full assembled plan."""
    print("SafetyValidator running...")
    return call_gemini(
        VALIDATOR_PROMPT,
        f"Full execution plan:\n{json.dumps(full_plan, indent=2)}"
    )

# ORCHESTRATOR

def run_execution_engine(raw_goal: str) -> dict:
    """
    Main pipeline orchestrator. Runs all 4 stages in sequence.

    Design philosophy: Each stage has one job and a strict output contract, separating concerns and making it easier to debug or swap out components.
    """
    print(f"\nExecution Engine starting...")
    print(f"Input: \"{raw_goal}\"\n")

    # Stage 1
    goal = parse_goal(raw_goal)
    constraints = goal.get("constraints", [])

    # Stage 2
    milestones = build_milestones(goal)

    # Stage 3
    print("TaskExpander running (4 weeks)...")
    weekly_plans = []
    for i, milestone in enumerate(milestones):
        print(f"         -> Week {i + 1}...")
        tasks = expand_tasks(milestone, constraints)
        weekly_plans.append({
            "milestone": milestone,
            "tasks": tasks
        })

    # Assemble full plan before validation
    full_plan = {
        "goal": goal,
        "weekly_plans": weekly_plans
    }

    # Stage 4
    validation = validate_plan(full_plan)

    output = {
        "meta": {
            "engine_version": "1.0.0",
            "model": "gemini-2.5-flash",
            "pipeline_stages": [
                "GoalParser",
                "MilestoneBuilder",
                "TaskExpander",
                "SafetyValidator"
            ]
        },
        "input": raw_goal,
        "goal": goal,
        "weekly_plans": weekly_plans,
        "validation": validation
    }

    quality = validation.get("overall_quality", "unknown").upper()
    passed = validation.get("passes", False)
    print(f"\nPipeline complete. Quality: {quality}")

    if not passed:
        print("  Validation issues found:")
        for issue in validation.get("issues", []):
            print(f"     - {issue}")

    return output

# ENTRY POINT

if __name__ == "__main__":
    goal_input = "I want to lose 10 pounds in 4 weeks while working a full-time job."

    result = run_execution_engine(goal_input)

    output_file = "execution_plan.json"
    with open(output_file, "w") as f:
        json.dump(result, f, indent=2)

    print(f"\nFull plan saved to: {output_file}")
    print("\nSummary")
    print(f"Goal:        {result['goal']['goal_title']}")
    print(f"Feasibility: {result['goal']['feasibility'].upper()} -- {result['goal']['feasibility_note']}")
    total_tasks = sum(len(w["tasks"]) for w in result["weekly_plans"])
    print(f"Total Tasks: {total_tasks} across 4 weeks")
    print(f"Validation:  {'Passed' if result['validation']['passes'] else 'Failed'}")
