# reh-ai-review

The goal of this program is to assess the similarity between pairs of medical procedure descriptions using Claude via Amazon Bedrock.

For each pair of procedure descriptions, we ask Claude to:
1. Assign a similarity score.
2. Assign a 'service match' score, indicating the likelihood that the two procedures belong to the same service line.
3. Categorize each procedure into a service line.

See `ai_review.py` for more details.
