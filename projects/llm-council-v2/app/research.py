"""Optional Tavily web research adapter."""
import requests
from .config import TAVILY_KEY

def web_search(query, max_results=5):
    if not TAVILY_KEY: return []
    try:
        r=requests.post("https://api.tavily.com/search",json={"api_key":TAVILY_KEY,"query":query,"search_depth":"basic","max_results":max_results,"include_answer":False},timeout=20)
        r.raise_for_status()
        results=r.json().get("results",[])
        return [{"title":x.get("title",""),"url":x.get("url",""),"content":x.get("content","")} for x in results]
    except Exception as e:
        return [{"title":"Research provider error","url":"","content":f"{type(e).__name__}: {e}"}]
