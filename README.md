# Review Triage

A small web app that turns a pile of negative traveler reviews into an action list:

1. **Filter** reviews rated 2 stars or below (adjustable).
2. **Classify** each review by issue type: queues, crowds, price & value, transport, food & beverage, staff & service, booking & redemption, or other.
3. **Route** each issue type to the team that owns it (the routing table is editable in the app).
4. **Report** issue shares by park, workload by team and the trend over time.
5. **Alert** when an issue type rises above a set multiple of its recent average.
6. **Check accuracy** against reviews labeled by hand.

The goal is to replace reading every review by hand with a repeatable workflow, and to show which problems to fix first.

## Data

- **Sample data** (`sample_reviews.csv`, `sample_labels.csv`): short illustrative reviews written for this demo, not real reviews.
- **Real data**: download these Kaggle datasets and upload the CSV files in the app:
  - *Disneyland Reviews* (about 42,000 TripAdvisor reviews of the California, Paris and Hong Kong parks)
  - *Reviews of Universal Studios* (50,000+ TripAdvisor reviews of the Florida, Singapore and Japan parks)

  The app detects the columns of both files. Any CSV with a review text column also works.

Limits: TripAdvisor reviewers lean toward Western travelers, review counts are not booking counts, and keyword rules miss context. The accuracy check shows how far the classifier can be trusted.

## Classifier

- **Keyword rules** (default): free, instant, no API key. Each review gets the issue type with the most keyword matches.
- **AI (Claude)**: appears when the `ANTHROPIC_API_KEY` environment variable is set. Optional `ANTHROPIC_MODEL` overrides the default model.

Built with AI assistance.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deploy on Render

1. On Render, choose **New → Web Service** and connect this GitHub repository.
2. Settings:
   - **Branch**: the branch that holds this folder
   - **Root Directory**: `review-triage`
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `streamlit run app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true`
   - **Instance type**: Free
3. Optional: under **Environment**, add `ANTHROPIC_API_KEY` to turn on AI classification.
