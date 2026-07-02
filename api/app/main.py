from fastapi import FastAPI

app = FastAPI(title="Overthinking Simulator")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


# Routers wired in as their tasks land:
#   POST /graphs                          — intake.py       (task 6)
#   GET  /graphs/{id}                     — main/snapshot   (task 7)
#   GET  /graphs/{id}/events              — events.py       (task 7)
#   POST /graphs/{id}/nodes/{nid}/expand  — expansion.py    (task 19)
