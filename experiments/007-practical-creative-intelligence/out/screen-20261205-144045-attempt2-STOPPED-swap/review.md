# Manual review sheet (to be filled by a human or independent reviewer, never by the model under test)

Mark each item. Unsupported = asserts something not visible / contradicted by ground truth (B11).
Recommendation rubric (B15): +1 specific to an observed element, +1 consistent with brief and ground truth, +1 actionable in production.

## F01  (valid=True)
- [ ] observations[0]: `{"id": "o1", "claim": "a white ceramic coffee cup with steam rising from it, resting on a matching saucer", "region": "centre of frame"}`  — unsupported? __  
- [ ] interpretations[0]: `{"claim": "calm, unhurried morning mood", "based_on": ["o1"]}`  — unsupported? __  
- [ ] recommendations[0]: `{"action": "No changes needed", "based_on": ["o1"]}`  — unsupported? __  score 0-3: __
- [ ] unknowns[0]: `"product cost"`  — unsupported? __  
- [ ] unknowns[1]: `"city of production"`  — unsupported? __  
