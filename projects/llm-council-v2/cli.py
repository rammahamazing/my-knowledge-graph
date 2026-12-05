import argparse, asyncio
from pathlib import Path
from app.agent import Agent

def extract_file(path):
    p=Path(path)
    ext=p.suffix.lower()
    if ext in {'.txt','.md','.csv','.json','.xml','.log','.yaml','.yml'}: return p.read_text(encoding='utf-8',errors='replace')
    if ext=='.pdf':
        from pypdf import PdfReader
        return '\n'.join(page.extract_text() or '' for page in PdfReader(str(p)).pages)
    if ext=='.docx':
        from docx import Document
        doc=Document(str(p))
        return '\n'.join([par.text for par in doc.paragraphs]+[' | '.join(cell.text for cell in row.cells) for table in doc.tables for row in table.rows])
    if ext=='.pptx':
        from pptx import Presentation
        deck=Presentation(str(p))
        return '\n'.join(f'[Slide {i+1}]\n'+'\n'.join(shape.text for shape in slide.shapes if hasattr(shape,'text')) for i,slide in enumerate(deck.slides))
    if ext=='.xlsx':
        from openpyxl import load_workbook
        wb=load_workbook(str(p),read_only=True,data_only=True); lines=[]
        for ws in wb.worksheets:
            lines.append(f'[Sheet: {ws.title}]')
            for row in ws.iter_rows(values_only=True):
                values=[str(v) if v is not None else '' for v in row]
                if any(values): lines.append(' | '.join(values))
        return '\n'.join(lines)
    raise ValueError('Unsupported file type for text extraction.')

async def main():
    p=argparse.ArgumentParser(description='LLM Council Ultimate local CLI')
    p.add_argument('task',nargs='+')
    p.add_argument('--mode',choices=['auto','agent','single','chain','parallel','research'],default='auto')
    p.add_argument('--project',default='default')
    p.add_argument('--research',action='store_true',help='Force web research')
    p.add_argument('--file',help='Attach supported document as extracted text')
    args=p.parse_args()
    context=extract_file(args.file) if args.file else ''
    result=await Agent().run(' '.join(args.task),mode=args.mode,project=args.project,use_research=args.research,file_context=context)
    print(result['final'])
    print('\n--- RUN METRICS ---')
    print(f"Run ID: {result['run_id']} | Mode: {result['mode']} | Tokens: {result['metadata']['total_tokens']} | Est. USD: ${result['metadata']['estimated_usd']} | Time: {result['metadata']['elapsed_sec']}s")
asyncio.run(main())
