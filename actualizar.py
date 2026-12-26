import xlrd, json, sys, pathlib
root=pathlib.Path(__file__).parent
book=xlrd.open_workbook(sys.argv[1])
def rows(sheet):
    s=book.sheet_by_name(sheet)
    keys=s.row_values(0)
    seen=set()
    for i in range(1,s.nrows):
        r=dict(zip(keys,s.row_values(i)))
        k=str(r['Clave']).strip()
        if not k: continue
        if k in seen: raise ValueError('Clave repetida '+k)
        seen.add(k)
        yield k,r
stock={k:r['Total'] for k,r in rows('Sheet')}
out=[]
for k,r in rows('PUBLICAR'):
    if stock.get(k,0)>0 and r['Descripcion']:
        out.append([k,r['Descripcion']])
if not out: raise ValueError('Sin candidatos')
(root/'productos.js').write_text('const productos='+json.dumps(out)+';',encoding='utf8')
print(len(out),'candidatos')
