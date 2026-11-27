# Prompt 05 — Documentation & First Reflection Draft

## Context
After verifying the live workflow and capturing terminal and Gmail screenshots, I asked the agent to document the server tools, omitted tools, prompts, and initial reflection structure.

## Prompt
```text
Update README.md so it clearly includes: 1. All the prompts we used to build and run the server. 2. A table of all tools in our server and what each one does. 3. A dedicated section explaining which tools we deliberately left out (send email and delete) and why. Also create reflection.md with sections covering what we built, how we verified the output, challenges we solved, and what we learned, plus a section for our AI usage declaration.
```

## Subsequent Review Finding
Reviewing the resulting `README.md` and `reflection.md` critically against the L06 slides and Assignment 1 feedback revealed several gaps that were fixed in Prompt 06:
- Prompts needed a dedicated numbered `prompts/` folder instead of living only inside `README.md`.
- An unedited AI placeholder note had been left in `README.md`.
- `reflection.md` was written in plural ("We") despite approved solo work, and missed the required **L05 vs L06** comparison section.
