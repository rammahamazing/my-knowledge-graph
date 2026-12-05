from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from pathlib import Path
import shutil, json, hashlib
from .db import init_db, recent_runs, add_feedback, add_benchmark, benchmark_items, memory_put, memory_get, memory_search, save_benchmark_result, document_put, document_search, documents_list, benchmark_history
from .agent import Agent
from .config import DATA_DIR, MODELS, BASE_URL

app=FastAPI(title="LLM Council Ultimate",version="3.1.0")
UPLOAD_DIR=DATA_DIR/"uploads"; UPLOAD_DIR.mkdir(exist_ok=True)

@app.on_event("startup")
def startup(): init_db()

class ChatRequest(BaseModel):
    task:str=Field(min_length=1,max_length=12000)
    mode:str="auto"
    project:str="default"
    research:bool=False
    file_context:str=""
class FeedbackRequest(BaseModel):
    run_id:int; rating:int=Field(ge=1,le=5); note:str=""
class MemoryRequest(BaseModel):
    project:str="default"; key:str=Field(min_length=1,max_length=120); value:str=Field(min_length=1,max_length=20000)
class BenchmarkRequest(BaseModel):
    prompt:str=Field(min_length=1,max_length=12000); category:str="general"
class BenchmarkRunRequest(BaseModel):
    ids:list[int]|None=None
class MemorySearchRequest(BaseModel):
    project:str="default"; query:str=Field(min_length=1,max_length=200)

@app.get("/",response_class=HTMLResponse)
def home(): return HTMLResponse((Path(__file__).parent/"../static/index.html").resolve().read_text(encoding="utf-8"))
@app.get("/api/health")
def health(): return {"status":"ok","version":"3.1.0","omniroute_base_url":BASE_URL,"models":MODELS}
@app.get("/api/runs")
def runs(): return recent_runs(50)
@app.post("/api/chat")
async def chat(req:ChatRequest):
    try: return await Agent().run(req.task,mode=req.mode,project=req.project,use_research=req.research,file_context=req.file_context)
    except Exception as e: raise HTTPException(502,f"LLM request failed: {type(e).__name__}: {e}")
@app.post("/api/feedback")
def feedback(req:FeedbackRequest): add_feedback(req.run_id,req.rating,req.note); return {"ok":True}
@app.post("/api/memory")
def put_memory(req:MemoryRequest): memory_put(req.project,req.key,req.value); return {"ok":True}
@app.get("/api/memory/{project}")
def get_memory(project:str): return memory_get(project)
@app.get("/api/memory/{project}/search")
def search_memory(project:str,q:str): return memory_search(project,q)
@app.get("/api/files/{project}")
def list_project_files(project:str): return documents_list(project)
@app.get("/api/files/{project}/search")
def search_project_files(project:str,q:str): return document_search(project,q)
@app.post("/api/benchmark")
def add_bench(req:BenchmarkRequest): add_benchmark(req.prompt,req.category); return {"ok":True}
@app.get("/api/benchmark")
def get_bench(): return benchmark_items()
@app.get("/api/benchmark/results")
def get_benchmark_history(): return benchmark_history(10)
@app.post("/api/benchmark/run")
async def run_bench(req:BenchmarkRunRequest):
    items=benchmark_items()
    if req.ids is not None: items=[x for x in items if x["id"] in req.ids]
    if not items: raise HTTPException(400,"No benchmark cases selected/found.")
    try:
        items=items[:25]
        result=await Agent().run_benchmark(items)
        payload={"count":len(result),"results":result}
        save_benchmark_result(payload)
        return payload
    except Exception as e: raise HTTPException(502,f"Benchmark failed: {type(e).__name__}: {e}")
@app.post("/api/files")
async def upload_file(file:UploadFile=File(...), project:str=Form("default")):
    name=Path(file.filename or "upload").name
    ext=Path(name).suffix.lower()
    if ext in {".exe",".bat",".cmd",".ps1",".sh",".msi",".dll",".py",".js",".vbs",".scr"}:
        raise HTTPException(400,"This file type is not accepted as inert project data.")
    data=await file.read()
    if len(data)>15*1024*1024: raise HTTPException(413,"File too large (maximum 15 MB).")
    safe_stem="".join(ch for ch in Path(name).stem if ch.isalnum() or ch in "-_ ")[:70].strip() or "upload"
    digest=hashlib.sha256((project+"\0").encode("utf-8")+data).hexdigest()[:16]
    dest=UPLOAD_DIR/f"{safe_stem}_{digest}{ext}"
    dest.write_bytes(data)
    extracted=""
    try:
        if ext==".pdf":
            from pypdf import PdfReader
            extracted="\n".join(page.extract_text() or "" for page in PdfReader(str(dest)).pages)
        elif ext in {".txt",".md",".csv",".json",".xml",".log",".yaml",".yml"}:
            extracted=data.decode("utf-8",errors="replace")
        elif ext==".docx":
            from docx import Document
            doc=Document(str(dest))
            extracted="\n".join([p.text for p in doc.paragraphs]+[" | ".join(cell.text for cell in row.cells) for table in doc.tables for row in table.rows])
        elif ext==".pptx":
            from pptx import Presentation
            presentation=Presentation(str(dest))
            extracted="\n".join(f"[Slide {i+1}]\n"+"\n".join(shape.text for shape in slide.shapes if hasattr(shape,"text")) for i,slide in enumerate(presentation.slides))
        elif ext==".xlsx":
            from openpyxl import load_workbook
            wb=load_workbook(str(dest),read_only=True,data_only=True)
            lines=[]
            for ws in wb.worksheets:
                lines.append(f"[Sheet: {ws.title}]")
                for row in ws.iter_rows(values_only=True):
                    cells=[str(v) if v is not None else "" for v in row]
                    if any(cells): lines.append(" | ".join(cells))
            extracted="\n".join(lines)
        else: extracted=f"Uploaded {name}. Text extraction is not available for this file type; use the file as a reference or paste relevant content."
    except Exception as e: extracted=f"[Text extraction failed: {type(e).__name__}: {e}]"
    clipped=extracted[:50000]
    document_put((project or "default")[:80],name,clipped,digest)
    return {"filename":name,"saved":str(dest.relative_to(DATA_DIR)),"text":clipped,"bytes":len(data),"project":project}
