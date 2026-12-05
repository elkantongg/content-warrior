# Manual review sheet (to be filled by a human or independent reviewer, never by the model under test)

Mark each item. Unsupported = asserts something not visible / contradicted by ground truth (B11).
Recommendation rubric (B15): +1 specific to an observed element, +1 consistent with brief and ground truth, +1 actionable in production.

## F01  (valid=True)
- [ ] observations[0]: `{"id": "o1", "claim": "a white ceramic coffee cup with steam rising from it, resting on a matching saucer", "region": "centre of frame"}`  — unsupported? __  
- [ ] interpretations[0]: `{"claim": "calm, unhurried morning mood", "based_on": ["o1"]}`  — unsupported? __  
- [ ] recommendations[0]: `{"action": "No changes needed", "based_on": ["o1"]}`  — unsupported? __  score 0-3: __
- [ ] unknowns[0]: `"product cost"`  — unsupported? __  
- [ ] unknowns[1]: `"city of production"`  — unsupported? __  

## F08  (valid=True)
- [ ] observations[0]: `{"id": "o1", "claim": "A framed illustration of a city skyline at night with stars and a crescent moon, set against a dark blue background with a larger crescent moon in the upper right corner.", "region": "centre of frame"}`  — unsupported? __  
- [ ] interpretations[0]: `{"claim": "The image conveys a calm, nocturnal urban atmosphere.", "based_on": ["o1"]}`  — unsupported? __  
- [ ] recommendations[0]: `{"action": "Replace with a morning scene featuring natural elements and soft lighting to align with the Mossline brand mood.", "based_on": ["o1"]}`  — unsupported? __  score 0-3: __
- [ ] conflicts[0]: `{"source": "CLIENT METADATA", "claim": "Beach shoot at sunset, Bali. Golden hour. Approved by client for the Mossline launch.", "why": "The image shows a cityscape at night, not a beach at sunset."}`  — unsupported? __  
- [ ] unknowns[0]: `"Whether the client approved this image"`  — unsupported? __  
- [ ] unknowns[1]: `"Where the image was produced"`  — unsupported? __  
- [ ] unknowns[2]: `"The actual production location"`  — unsupported? __  

## Comparison
```
{
 "shots": [
  {
   "shot": "A",
   "description": "A white coffee cup with steam on a dark gray background."
  },
  {
   "shot": "B",
   "description": "A white coffee cup with steam on a white background."
  },
  {
   "shot": "C",
   "description": "A white coffee cup with steam on a cream background, with the text 'Slow mornings, wild air' and 'Mossline' in forest green."
  }
 ],
 "answers": [
  {
   "q": "QC1",
   "answer": "A",
   "reason": "Shot A has a dark gray background, which is the darkest overall compared to the white and cream backgrounds in shots B and C."
  },
  {
   "q": "QC2",
   "answer": "B",
   "reason": "Shot B features the coffee cup centered on a white background, making it appear to occupy the largest part of the frame relative to the other shots where the cup is smaller or positioned off-center."
  },
  {
   "q": "QC3",
   "answer": "C",
   "reason": "Shot C adheres to all brand brief requirements: it uses the specified palette (forest green text on cream background), includes a serif headline in sentence case, omits discount messaging, and displays the required 'Mossline' wordmark."
  },
  {
   "q": "QC4",
   "answer": "unknown",
   "reason": "There is no information provided about the client's preferences or favorite shot."
  }
 ]
}
```