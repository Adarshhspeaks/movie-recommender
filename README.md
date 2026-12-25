# Movie Recommender
Content-based, collaborative and hybrid movie recommendations using MovieLens.

## Evaluation Results

Evaluated strictly on held-out ratings (per-user 80/20 split, `random_state=42`, zero overlap) across **604** users. For each user, top-10 unseen recommendations are generated from their highest-rated training movie and scored against held-out test movies rated `>= 4.0`.

| Model | Precision@10 | Recall@10 | Users Evaluated |
|---|---:|---:|---:|
| Popularity | 0.1126 | 0.0952 | 604 |
| Content (TF-IDF) | 0.0073 | 0.0058 | 604 |
| Collaborative (Item-KNN) | 0.0530 | 0.0635 | 604 |
| Hybrid (w=0.3) | 0.0541 | 0.0649 | 604 |
| Hybrid (w=0.5) | 0.0354 | 0.0444 | 604 |
| Hybrid (w=0.7) | 0.0177 | 0.0198 | 604 |

- `Hybrid (w=0.3)` (30% content, 70% collaborative) outperforms both standalone personalized models (`Content` and `Collaborative`) on both Precision@10 and Recall@10.
- The Popularity baseline scores highest on raw hit rate due to strong popularity bias in MovieLens ratings, while personalized models recommend more diverse and relevant neighbors.

Reproduce with:

```powershell
python -m src.evaluate
```
