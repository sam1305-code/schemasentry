from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.agents.workflow import run_analysis
from app.config import settings
from app.dependency_graph.engine import DependencyEngine
from app.models import Analysis, AnalysisRequest

app = FastAPI(
    title="SchemaSentry API",
    version="0.1.0",
    description="Deterministic and agentic contract-change intelligence",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
STORE: dict[str, Analysis] = {}


def get_analysis(analysis_id: str) -> Analysis:
    if analysis_id not in STORE:
        raise HTTPException(404, "Analysis not found")
    return STORE[analysis_id]


@app.get("/health")
def health():
    return {"status": "ok", "llm_provider": settings.llm_provider, "offline_capable": True}


@app.post("/analysis/run", response_model=Analysis)
def analyze(request: AnalysisRequest):
    base = settings.ecosystem_path / "versions"
    v1 = Path(request.v1_path) if request.v1_path else base / "v1"
    v2 = Path(request.v2_path) if request.v2_path else base / "v2"
    if not v1.is_dir() or not v2.is_dir():
        raise HTTPException(400, "Both version paths must be directories")
    result = run_analysis(v1, v2)
    STORE[result.analysis_id] = result
    return result


@app.get("/analysis/{analysis_id}", response_model=Analysis)
def analysis(analysis_id: str):
    return get_analysis(analysis_id)


@app.get("/analysis/{analysis_id}/changes")
def changes(analysis_id: str):
    return get_analysis(analysis_id).changes


@app.get("/analysis/{analysis_id}/blast-radius")
def blast(analysis_id: str):
    return get_analysis(analysis_id).impacts


@app.get("/analysis/{analysis_id}/recommendations")
def recommendations(analysis_id: str):
    return get_analysis(analysis_id).recommendations


@app.get("/analysis/{analysis_id}/tests")
def tests(analysis_id: str):
    return get_analysis(analysis_id).tests


@app.get("/services")
def services():
    return sorted(p.name for p in (settings.ecosystem_path / "versions/v2").iterdir() if p.is_dir())


@app.get("/services/{service_name}")
def service(service_name: str):
    path = settings.ecosystem_path / "versions/v2" / service_name
    if not path.is_dir():
        raise HTTPException(404, "Service not found")
    return {"name": service_name, "files": [p.name for p in path.iterdir()]}


@app.get("/graph/dependencies")
def graph():
    return DependencyEngine(settings.ecosystem_path / "versions/v2").export()
