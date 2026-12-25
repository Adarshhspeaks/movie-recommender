from fastapi import FastAPI

app = FastAPI(
    title="Movie Recommender API",
    version="1.0.0",
    description="Content-based, collaborative, and hybrid movie recommendations.",
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}
