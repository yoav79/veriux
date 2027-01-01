// Las propuestas se calculan sobre el catálogo cargado. Solo Vero confirma una familia.
window.familias=(()=>{
  const catalogo=new Map(productos), soloArchivo=location.protocol==='file:'
  const dlg=el('familiaDlg'), personalizadas=new Map(), detectadas=new Map()
  const titulo=s=>s.toLowerCase().replace(/^./,x=>x.toUpperCase())
  const formatos=[
    [/^MARCATEXTO VISION PLUS /,'Marcatextos Vision Plus','Por pieza'],
    [/^MARC PIZARRON MAGISTRAL /,'Marcadores Magistral','Para pizarrón · Por pieza'],
    [/^BOL AZOR PIN POINT (?:MEDIANO|FINO) /,'Bolígrafos Azor Pin Point','Por pieza'],
    [/^PASTA BARRILITO T\/CARTA (?:C\/20 JUEGOS )?/,'Pastas Barrilito tamaño carta','Paquete de 20 juegos']
  ]
  const colores='AZUL|ROJO|AMARILLO|NARANJA|BLANCO|NEGRO|VERDE|ROSA|GRIS|MORADO|LILA|CAFÉ|CAFE|TRANSPARENTE|VIOLETA|TURQUESA|PLATA|ORO'
  const patron=new RegExp('^(.+?) (('+colores+')(?: (?:CLARO|OSCURO|OBSCURO|REY|PASTEL|BANDERA|LIMON|LIMÓN|CIELO))?)$')
  function variante(clave){
    const descripcion=catalogo.get(clave), n=descripcion.trim().toUpperCase().replace(/\s+/g,' ')
    const formato=formatos.find(([re])=>re.test(n)), m=n.match(patron)
    const grupo=formato===formatos[2]?(n.includes(' MEDIANO ')?'Mediana':'Fina'):''
    const etiqueta=titulo(formato?n.replace(formato[0],'').replace(/ C\/20$/,''):m?.[2]||n)
    return {clave,descripcion,grupo,etiqueta}
  }
  for(const [clave,descripcion] of productos){
    const n=descripcion.trim().toUpperCase().replace(/\s+/g,' ')
    const erp=window.erpPorClave?.get(clave)
    if(erp){
      if(erp.familia){
        const id=JSON.stringify([erp.familia,erp.unidad])
        if(!detectadas.has(id))detectadas.set(id,{nombre:erp.familia,unidad:erp.unidad,variantes:[]})
        detectadas.get(id).variantes.push({clave,descripcion,grupo:'',etiqueta:erp.variante||descripcion})
      }
      continue
    }
    const formato=formatos.find(([re])=>re.test(n)), m=n.match(patron)
    if(!formato&&!m)continue
    const nombre=formato?.[1]||titulo(m[1])
    if(!detectadas.has(nombre))detectadas.set(nombre,{nombre,unidad:formato?.[2]||'',variantes:[]})
    detectadas.get(nombre).variantes.push(variante(clave))
  }
  const propuestas=[...detectadas.values()].filter(f=>f.variantes.length>=2)
  const porClave=new Map()
  let enFamilias=false, ultima='', editando=[], filasFam=[], cargando=false
  const btn=(padre,texto,fn)=>{
    const b=document.createElement('button')
    b.type='button';b.className='sec';b.textContent=texto;b.onclick=fn;padre.append(b);return b
  }
  function todas(){
    return [...personalizadas.values(),...propuestas.filter(f=>{
      const anterior=personalizadas.get(normalizar(f.nombre))
      return !anterior||anterior.variantes.length!==f.variantes.length||
        f.variantes.some(v=>!anterior.variantes.some(a=>a.clave===v.clave))
    })]
  }
  function indexar(){
    porClave.clear()
    for(const f of todas())for(const v of f.variantes)if(!porClave.has(v.clave))porClave.set(v.clave,f)
    for(const [k,tr] of filas){
      tr.querySelector('.abrirFam')?.remove()
      if(porClave.has(k))btn(tr.cells[1],'Ver familia',()=>abrir(porClave.get(k))).classList.add('abrirFam')
    }
    ultima='';actualizar()
  }
  const localKey='veriux.familias.1'
  async function recuperar(){
    try{
      const lista=soloArchivo?JSON.parse(localStorage.getItem(localKey)||'[]'):await (await fetch('/api/familias')).json()
      for(const f of lista)personalizadas.set(normalizar(f.nombre),{...f,guardada:true})
      indexar()
    }catch{msg('No se pudieron recuperar las familias guardadas. Puedes usar las sugerencias.')}
  }
  async function guardar(f){
    const copia=new Map(personalizadas)
    copia.set(normalizar(f.nombre),{...f,guardada:true})
    if(soloArchivo)localStorage.setItem(localKey,JSON.stringify([...copia.values()]))
    else{
      const r=await fetch('/api/familias',{method:'PUT',headers:{'Content-Type':'application/json','X-Veriux':'familias'},body:JSON.stringify(f)})
      if(!r.ok)throw Error('No se guardó la familia')
    }
    personalizadas.set(normalizar(f.nombre),{...f,guardada:true})
    indexar()
  }
  function vista(si){
    enFamilias=si
    el('modoFam').setAttribute('aria-pressed',si)
    if(si)document.querySelectorAll('[data-modo]').forEach(b=>b.classList.remove('on'))
    el('tbody').closest('table').hidden=si
    el('listaFam').hidden=!si
    el('nota_datos').hidden=si
    ultima='';actualizar()
  }
  el('modoFam').onclick=()=>vista(!enFamilias)
  function actualizar(){
    pintarSimple()
    const q=normalizar(el('q').value.trim())
    const marca=JSON.stringify([q,el('incluirAgotados').checked,enFamilias,estado.items.map(i=>i.id)])
    if(marca===ultima)return
    ultima=marca
    const sueltas=estado.items.filter(i=>!i.familia&&i.variantes.length===1)
    const sugerir=el('sugerirFam'), mis=el('misFam')
    sugerir.replaceChildren();mis.replaceChildren()
    const activas=new Set()
    for(const i of estado.items)if(i.familia&&!activas.has(i.familia)){
      activas.add(i.familia)
      btn(mis,i.name+' · Editar',()=>editar(i))
      const quitar=btn(mis,'Quitar',()=>{
        if(!confirm('¿Quitar '+i.name+' de esta tanda? La familia guardada se conserva.'))return
        estado.items=estado.items.filter(x=>x.familia!==i.familia)
        if(!actual())estado.editingId=null
        render()
      })
      quitar.setAttribute('aria-label','Quitar '+i.name)
    }
    const claves=new Set(sueltas.map(i=>i.key))
    const vistas=new Set()
    if(sueltas.length>=2){
      for(const f of todas()){
        const vs=f.variantes.filter(v=>claves.has(v.clave))
        if(vs.length<2||vistas.has(f.nombre))continue
        vistas.add(f.nombre)
        btn(sugerir,'Agrupar '+vs.length+' · '+f.nombre,()=>abrir(f,[],claves))
      }
      btn(sugerir,'Crear familia con mi selección',()=>abrir({nombre:'',unidad:'',variantes:sueltas.map(i=>variante(i.key))}))
    }
    sugerir.hidden=!sugerir.childElementCount
    if(!enFamilias)return
    const lista=el('listaFam')
    lista.replaceChildren()
    btn(lista,'+ Nueva familia',()=>abrir({nombre:'',unidad:'',variantes:[]}))
    for(const familia of todas()){
      const f={...familia,variantes:familia.variantes.filter(v=>!ocultarAgotado(v.clave))}
      if(!f.variantes.length)continue
      if(q&&!normalizar([f.nombre,...f.variantes.map(v=>v.clave+' '+v.descripcion)].join(' ')).includes(q))continue
      const d=document.createElement('details'), t=document.createElement('summary')
      t.textContent=f.nombre+' · '+f.variantes.length+' claves · '+(f.guardada?'Guardada':'Sugerida')
      d.append(t)
      for(const v of f.variantes){
        const p=document.createElement('p')
        p.textContent=v.clave+(sinExistencia(v.clave)?' · Sin existencia':'')+' · '+(catalogo.get(v.clave)||'Ya no está en el catálogo')
        d.append(p)
      }
      btn(d,'Elegir variantes',()=>abrir(f))
      lista.append(d)
    }
    if(!lista.querySelector('details'))lista.append(' Sin familias coincidentes.')
  }
  const seleccion=()=>filasFam.filter(x=>x.sel.checked)
  function informar(){
    const claves=new Set(seleccion().map(v=>v.clave))
    const quedan=estado.items.filter(i=>!editando.includes(i)&&!claves.has(i.key)).length
    const paginas=Math.ceil(claves.size/6)
    el('famInfo').textContent=claves.size+' claves · '+paginas+' publicación(es) · '+(quedan+paginas)+' de '+MAX+' espacios'
  }
  function agregarFila(v,checked){
    if(ocultarAgotado(v.clave)&&!editando.some(i=>i.variantes.some(x=>x.clave===v.clave)))return
    const item=estado.items.find(i=>i.variantes.some(a=>a.clave===v.clave))
    const precio=item?.familia?item.variantes.find(a=>a.clave===v.clave).precio:item?.price
    const fila=document.createElement('div')
    fila.className='famFila'
    fila.innerHTML='<label><input type="checkbox"><b></b><small></small></label><label>Color o variante<input maxlength="50"></label><label>Subgrupo<input maxlength="35" placeholder="Opcional"></label><label>Precio MXN<input type="number" min=".01" max="999999" step=".01"></label>'
    const [sel,etiqueta,grupo,valor]=fila.querySelectorAll('input')
    const actual=catalogo.get(v.clave)
    sel.disabled=!actual||!!(item&&!editando.includes(item)&&(item.familia||item.variantes.length>1))
    sel.checked=checked&&!sel.disabled
    fila.querySelector('b').textContent=' '+v.clave+(sinExistencia(v.clave)?' · Sin existencia':'')
    fila.querySelector('small').textContent=!actual?'Fuera de catálogo':sel.disabled?'Ya agrupada':(actual!==v.descripcion?'Cambió · ':'')+actual
    etiqueta.value=v.etiqueta;grupo.value=v.grupo;valor.value=precio||''
    sel.onchange=informar
    filasFam.push({clave:v.clave,sel,etiqueta,grupo,valor})
    el('famFilas').append(fila)
  }
  function abrir(f,items=[],claves=null){
    editando=items;filasFam=[]
    el('famFilas').replaceChildren()
    el('famResultados').replaceChildren()
    el('famBuscar').value=el('famComun').value=''
    el('famNombre').value=f.nombre
    const unidades=new Set(estado.items.filter(i=>f.variantes.some(v=>v.clave===i.key)).map(i=>i.unit.trim()).filter(Boolean))
    el('famUnidad').value=items.length?f.unidad:unidades.size===1?[...unidades][0]:unidades.size>1?'':f.unidad
    el('famRecordar').checked=true
    el('famCrear').textContent=items.length?'Actualizar familia':'Agregar familia'
    for(const v of f.variantes)agregarFila(v,(!claves||claves.has(v.clave))&&catalogo.get(v.clave)===v.descripcion)
    informar();dlg.showModal();dlg.scrollTop=0
  }
  function editar(i){
    const items=estado.items.filter(x=>x.familia===i.familia)
    const vs=items.flatMap(x=>x.variantes.map(v=>({clave:v.clave,etiqueta:v.color,grupo:v.grupo,descripcion:catalogo.get(v.clave)})))
    const otras=personalizadas.get(normalizar(i.name))||porClave.get(i.key)
    const claves=new Set(vs.map(v=>v.clave))
    if(otras)vs.push(...otras.variantes.filter(v=>!claves.has(v.clave)))
    abrir({nombre:i.name,unidad:i.unit,variantes:vs},items,claves)
  }
  el('famBuscar').oninput=()=>{
    const caja=el('famResultados'), q=normalizar(el('famBuscar').value.trim())
    caja.replaceChildren()
    if(!q)return
    for(const [k,n] of productos){
      if(ocultarAgotado(k))continue
      if(!normalizar(k+' '+n).includes(q)||filasFam.some(x=>x.clave===k))continue
      btn(caja,k+' · '+n,()=>{agregarFila(variante(k),true);el('famBuscar').value='';caja.replaceChildren();informar()})
      if(caja.childElementCount>=8)break
    }
  }
  el('famCerrar').onclick=()=>dlg.close()
  el('famAplicar').onclick=()=>{
    const p=el('famComun')
    if(!p.value||!p.reportValidity())return
    for(const r of seleccion())r.valor.value=p.value
    p.value=''
  }
  function definicion(){
    const nombre=el('famNombre').value.trim(), unidad=el('famUnidad').value.trim()
    const variantes=seleccion().map(x=>({clave:x.clave,descripcion:catalogo.get(x.clave),etiqueta:x.etiqueta.value.trim(),grupo:x.grupo.value.trim()}))
    if(!nombre||!unidad||variantes.length<2||variantes.some(v=>!v.etiqueta))throw Error('Indica nombre, presentación y al menos dos variantes con etiqueta.')
    return {nombre,unidad,variantes}
  }
  async function recordar(f){
    const previa=personalizadas.get(normalizar(f.nombre))
    if(previa&&JSON.stringify(previa.variantes)!==JSON.stringify(f.variantes)&&
       !confirm('¿Actualizar las claves guardadas de '+f.nombre+'? Cancela y desmarca Recordar para usar solo esta selección.'))return false
    try{await guardar(f);return true}
    catch{throw Error('No se guardó. Revisa el servicio o desmarca Recordar para continuar.')}
  }
  async function ejecutar(fn){
    if(cargando)return
    cargando=true
    el('familiaDlg').inert=true
    try{await fn()}catch(e){el('famInfo').textContent=e.message}
    finally{cargando=false;dlg.inert=false}
  }
  dlg.oncancel=e=>{if(cargando)e.preventDefault()}
  btn(el('famRecordar').parentElement,'Solo guardar familia',()=>ejecutar(async()=>{
    if(await recordar(definicion())){dlg.close();vista(true);msg('Familia guardada sin precios.')}
  }))
  el('famCrear').onclick=()=>ejecutar(async()=>{
    const f=definicion(), seleccionadas=seleccion()
    if(el('famComun').value)throw Error('Pulsa Aplicar a marcadas o borra el precio común.')
    if(seleccionadas.some(x=>!x.valor.value||!x.valor.checkValidity()))throw Error('Revisa los precios de todas las variantes marcadas.')
    const vs=f.variantes.map((v,k)=>({clave:v.clave,color:v.etiqueta,grupo:v.grupo,hex:'',precio:seleccionadas[k].valor.value}))
    const claves=new Set(vs.map(v=>v.clave))
    const previas=estado.items.filter(i=>editando.includes(i)||(!i.familia&&i.variantes.length===1&&claves.has(i.key)))
    const paginas=Math.ceil(vs.length/6)
    if(estado.items.length-previas.length+paginas>MAX)throw Error('Superas 10 publicaciones. Guarda la familia y elige menos variantes en esta tanda.')
    if(previas.some(i=>!i.familia&&i.unit.trim()&&i.unit.trim()!==f.unidad)&&!confirm('Las presentaciones son distintas. ¿Usar «'+f.unidad+'» para todas?'))return
    if(el('famRecordar').checked&&!await recordar(f))return
    crearGrupo(f,vs,previas,editando,paginas)
  })
  function crearGrupo(f,vs,previas,anteriores,paginas){
    const lote=estado.nextId++, nuevas=[]
    for(let k=0;k<paginas;k++){
      const parte=vs.slice(Math.floor(k*vs.length/paginas),Math.floor((k+1)*vs.length/paginas))
      const i=nuevoItem(parte[0].clave,f.nombre)
      const consulta=[f.nombre,...new Set(parte.map(v=>[v.grupo,v.color].filter(Boolean).join(' ')))].join(' ').slice(0,250)
      Object.assign(i,{id:estado.nextId++,familia:lote,name:f.nombre,unit:f.unidad,consulta,
        price:parte[0].precio,variantes:parte,pagina:k+1,paginas,plantilla:'C'})
      const antes=anteriores.find(x=>x.variantes.map(v=>v.clave).join('|')===parte.map(v=>v.clave).join('|'))
      i.estilo=antes?.estilo||(/Magistral|Barrilito/i.test(f.nombre)?'B':/Vision Plus/i.test(f.nombre)?'C':'A')
      if(antes){
        i.photo=antes.photo;i.porGuardar=antes.porGuardar;i.composicion=antes.composicion;i.partes=antes.partes
        i.plantilla=antes.plantilla;i.plantillaManual=antes.plantillaManual
      }
      nuevas.push(i)
    }
    const posicion=previas.length?indiceDe(previas[0]):estado.items.length
    estado.items=estado.items.filter(i=>!previas.includes(i))
    estado.items.splice(posicion,0,...nuevas)
    estado.editingId=nuevas[0].id;estado.draft=null
    dlg.close()
    for(const i of nuevas)if(!i.photo)i.recuperando=componer(i,previas)
    render()
    msg(f.nombre+' · '+vs.length+' claves en '+paginas+' publicación(es).')
  }
  async function componer(i,previas){
    const turno=i.tok
    try{
      const fuentes=i.variantes.map(v=>previas.find(x=>!x.familia&&x.key===v.clave))
      await Promise.all(fuentes.map(x=>x?.recuperando))
      const fotos=await Promise.all(i.variantes.map(async(v,k)=>{
        if(fuentes[k]?.photo)return fuentes[k].photo
        const grupo=previas.find(x=>x.familia&&x.variantes.some(a=>a.clave===v.clave))
        const parte=grupo?.partes?.[grupo.variantes.findIndex(a=>a.clave===v.clave)]
        if(parte)return parte
        if(soloArchivo)return null
        const r=await fetch('/api/biblioteca/principales?claves='+encodeURIComponent(v.clave))
        const f=(await r.json()).principales[v.clave]
        if(!f||f.revisar||f.descripcion&&f.descripcion.trim()!==catalogo.get(v.clave).trim())return null
        const img=await fetch('/api/biblioteca/imagen/'+f.foto_id+'/proc')
        if(!img.ok)return null
        return cargarFoto(await img.blob())
      }))
      if(i.photo||turno!==i.tok||!estado.items.includes(i))return
      i.partes=fotos
      if(!fotos.every(Boolean))return
      i.photo=i.porGuardar=i.composicion=collage(fotos)
      i.confirmed=false
      render()
    }catch{/* Una imagen inaccesible deja disponible la búsqueda general. */}
  }
  function collage(fotos){
      const src=document.createElement('canvas')
      src.width=1500;src.height=900
      const ctx=src.getContext('2d'), cols=fotos.length<=3?fotos.length:Math.ceil(fotos.length/2)
      const w=1500/cols,h=900/Math.ceil(fotos.length/cols)
      ctx.fillStyle='#fff';ctx.fillRect(0,0,1500,900)
      fotos.forEach((p,j)=>{
        const scale=Math.min((w-16)/p.w,(h-16)/p.h)
        ctx.drawImage(p.src,(j%cols+.5)*w-p.w*scale/2,(Math.floor(j/cols)+.5)*h-p.h*scale/2,p.w*scale,p.h*scale)
      })
      return {src,w:1500,h:900,name:'Composición de '+fotos.length+' fotografías'}
  }
  function completarFotos(i,usar){
    const dialog=document.createElement('dialog')
    dialog.className='componerFam'
    const encabezado=document.createElement('h2')
    encabezado.textContent=i.name
    dialog.append(encabezado)
    const fotos=i.variantes.map((_,j)=>i.partes?.[j]||null)
    const aviso=document.createElement('p')
    i.variantes.forEach((v,j)=>{
      const fila=document.createElement('label'), mini=document.createElement('canvas'), archivo=document.createElement('input')
      mini.width=100;mini.height=80
      archivo.type='file';archivo.accept='image/jpeg,image/png,image/webp'
      function pintarMini(){
        const p=fotos[j], ctx=mini.getContext('2d')
        ctx.clearRect(0,0,100,80)
        if(!p)return
        const k=Math.min(100/p.w,80/p.h)
        ctx.drawImage(p.src,50-p.w*k/2,40-p.h*k/2,p.w*k,p.h*k)
      }
      archivo.onchange=async()=>{
        if(!archivo.files[0])return
        fotos[j]=null;archivo.disabled=true;listo.disabled=true
        try{fotos[j]=await cargarFoto(archivo.files[0]);aviso.textContent=''}
        catch{aviso.textContent='No se pudo leer esa foto. Prueba con otra.'}
        finally{archivo.disabled=false;pintarMini();listo.disabled=!fotos.every(Boolean)}
      }
      fila.append(mini,[v.clave,v.grupo,v.color].filter(Boolean).join(' · '),archivo)
      dialog.append(fila);pintarMini()
    })
    dialog.append(aviso)
    btn(dialog,'Cancelar',()=>dialog.close())
    const listo=btn(dialog,'Usar composición',()=>{
      i.partes=fotos;i.composicion=collage(fotos)
      dialog.close();usar(i.composicion)
    })
    listo.disabled=!fotos.every(Boolean)
    dialog.onclose=()=>dialog.remove()
    document.body.append(dialog);dialog.showModal()
  }
  function dibujar(c,d,w,h,logo){
    const vs=d.variantes,B=d.plantilla==='B',oscuro='#50096a',oro='#ffda26',blanco='#fff'
    const ink=B?blanco:oscuro, fondo=B?oscuro:d.plantilla==='C'?'#faf4ff':blanco
    let ok=!!(completo(d)&&logo.naturalWidth&&vs.length<=6)
    const comun=vs.every(v=>+v.precio===+vs[0].precio)
    const dinero=v=>'$'+Number(v.precio).toFixed(2)
    const caja=(x,y,a,b,r,color)=>{c.fillStyle=color;c.beginPath();c.roundRect(x,y,a,b,r);c.fill()}
    function texto(t,x,y,max,size,min,color=ink,align='center'){
      c.fillStyle=color;c.textAlign=align
      for(let n=size;n>=min;n--){
        c.font='bold '+n+'px Arial, "Open Sans", sans-serif'
        if(c.measureText(t).width<=max){c.fillText(t,x,y);return}
      }
      ok=false;c.fillText('Acorta el texto',x,y,max)
    }
    c.save()
    try{
      c.setTransform(w/1080,0,0,h/1920,0,0);c.textBaseline='middle'
      caja(0,0,1080,1920,0,fondo)
      caja(334,38,412,202,32,blanco)
      if(logo.naturalWidth)c.drawImage(logo,290,420,920,500,357,42,366,195)
      if(d.paginas>1)texto(d.pagina+' / '+d.paginas,930,128,160,42,32)
      const partes=d.name.split(' ')
      let corte=1
      for(let j=2;j<partes.length;j++)if(Math.abs(partes.slice(0,j).join(' ').length-d.name.length/2)<Math.abs(partes.slice(0,corte).join(' ').length-d.name.length/2))corte=j
      if(partes.length>1){
        texto(partes.slice(0,corte).join(' '),540,313,972,100,48)
        texto(partes.slice(corte).join(' '),540,416,972,100,48)
      }else texto(d.name,540,364,972,100,48)
      const top=comun?956:1110
      caja(60,493,960,top-500,44,blanco)
      if(d.photo){
        const p=d.photo,k=Math.min(918/p.w,(top-528)/p.h)
        c.drawImage(p.src,540-p.w*k/2,(top+486-p.h*k)/2,p.w*k,p.h*k)
      }else texto('Falta fotografía',540,740,850,48,38,oscuro)
      if(comun){
        caja(235,968,610,142,70,oro)
        texto(dinero(vs[0]),540,1042,570,124,64,oscuro)
      }
      texto(d.unit,540,1160,960,46,30,B?oro:ink)
      const grupos=[...new Set(vs.map(v=>v.grupo))]
      const doble=grupos.length===2&&grupos.every(Boolean)&&grupos.every(g=>vs.filter(v=>v.grupo===g).length<=3)
      const bloques=doble?grupos.map(g=>vs.filter(v=>v.grupo===g)):[vs]
      bloques.forEach((lista,col)=>{
        const x=60+col*490,ancho=doble?470:960, alto=doble?330:406
        caja(x,1210,ancho,412,34,B?blanco:'#f0e7fa')
        if(doble){
          caja(x,1210,ancho,74,26,col?oro:oscuro)
          texto(lista[0].grupo,x+ancho/2,1248,ancho-30,41,30,col?oscuro:blanco)
        }
        const paso=alto/lista.length
        lista.forEach((v,j)=>{
          const y=1210+(doble?76:0)+paso*(j+.5), color=v.hex||tonos[colorDe(v.color)]||'#e2d6ef'
          if(j)caja(x+20,y-paso/2,ancho-40,2,1,'#decfea')
          caja(x+19,y-19,38,38,19,'#c3b9cc');caja(x+21,y-17,34,34,17,color)
          const etiqueta=!doble&&v.grupo?v.grupo+' · '+v.color:v.color
          if(doble){
            texto(etiqueta,x+72,y-18,comun?365:190,36,27,oscuro,'left')
            texto(v.clave,x+72,y+21,comun?365:190,30,25,'#564769','left')
          }else{
            texto(etiqueta,x+78,y,comun?565:400,vs.length>4?38:46,28,oscuro,'left')
            texto(v.clave,x+(comun?916:679),y,comun?254:189,36,26,'#564769','right')
          }
          if(!comun)texto(dinero(v),x+ancho-22,y,doble?178:239,doble?47:vs.length>4?44:57,32,oscuro,'right')
        })
      })
      caja(60,1662,960,108,54,B?oro:oscuro)
      texto('Responde a este estado para pedir',540,1716,910,49,35,B?oscuro:blanco)
      texto('Precios sujetos a cambio sin previo aviso',540,1818,990,36,28)
      texto('y hasta agotar existencias.',540,1863,990,36,28)
      return ok
    }finally{c.restore()}
  }
  // La bandeja sigue siendo la única fuente de productos, precios y fotos.
  const simple=el('rapido'), avanzado=el('avanzado')
  const preguntas=new Set(), desglosadas=new Set()
  const tonos={amarillo:'#ffdc36',rosa:'#fc81bc',negro:'#282332',azul:'#3777dc',naranja:'#ff8823',rojo:'#ee4040',verde:'#36aa7c',blanco:'#fff',transparente:'#eee',morado:'#8742c4'}
  const grupos=[...propuestas]
  const conocidas=new Set(grupos.flatMap(f=>f.variantes.map(v=>v.clave)))
  for(const [clave,nombre] of productos)if(!conocidas.has(clave)){
    grupos.push({nombre,unidad:window.erpPorClave?.get(clave)?.unidad||'',variantes:[variante(clave)]})
  }
  for(const f of grupos){
    f.busqueda=normalizar([f.nombre,f.unidad,...f.variantes.map(v=>v.clave+' '+v.descripcion+' '+v.grupo+' '+(window.erpPorClave?.get(v.clave)?.categoria||''))].join(' '))
    f.keys=new Set(f.variantes.map(v=>v.clave))
  }
  function nodo(p,t,s='',clase=''){
    const n=document.createElement(t)
    n.textContent=s;n.className=clase;p.append(n);return n
  }
  function validar(){
    const n=estado.items.length
    const falta=estado.items.some(i=>i.variantes.some(v=>!/^\d+(\.\d{1,2})?$/.test(i.familia?v.precio:i.price)||Number(i.familia?v.precio:i.price)<=0))
    const aviso=preguntas.size?'Elige juntos o por separado':!n?'Elige un producto':falta?'Revisa los precios':estado.items.some(i=>!i.unit.trim())?'Indica la presentación':''
    el('sel_txt').textContent=(n?n+' de 10 publicaciones':'')+(n&&aviso?' · ':'')+aviso
    el('ir_fotos').disabled=!!aviso
  }
  function cambiar(f,previas,vs,modo){
    const juntas=modo!=='varias'&&vs.length>1
    const paginas=juntas?Math.ceil(vs.length/6):vs.length
    if(estado.items.length-previas.length+paginas>MAX){
      el('sel_txt').textContent='Máximo 10 publicaciones. Elige menos colores o agrúpalos.'
      return
    }
    const unidad=previas[0]?.unit??f.unidad
    const conservar=v=>previas.find(i=>!i.familia&&i.key===v.clave)
    if(previas.some(i=>i.familia&&i.photo&&!i.composicion||!i.familia&&i.photo&&!vs.some(v=>v.clave===i.key))
      &&!confirm('Esta selección cambia la foto actual. ¿Continuar y revisarla en Fotografías?'))return
    if(juntas&&previas.some(i=>i.unit&&i.unit!==unidad)&&!confirm('¿Usar «'+unidad+'» para todos?'))return
    if(modo==='preguntar'&&vs.length>1)preguntas.add(f)
    else preguntas.delete(f)
    if(vs.length<2)desglosadas.delete(f)
    if(juntas&&modo==='una'&&previas.length&&previas.every(i=>i.familia===previas[0].familia&&i.familia)&&
      previas.flatMap(i=>i.variantes).map(v=>v.clave).join('|')===vs.map(v=>v.clave).join('|')){
      pintarSimple()
      return
    }
    if(juntas){
      crearGrupo({...f,unidad},vs,previas,previas.filter(i=>i.familia),paginas)
      return
    }
    const nuevas=vs.map(v=>{
      const antes=conservar(v)
      if(antes)return antes
      const i=nuevoItem(v.clave,catalogo.get(v.clave))
      Object.assign(i,{id:estado.nextId++,unit:unidad,price:v.precio})
      const grupo=previas.find(x=>x.familia&&x.variantes.some(a=>a.clave===v.clave))
      const parte=grupo?.partes?.[grupo.variantes.findIndex(a=>a.clave===v.clave)]
      if(parte)i.photo=i.porGuardar=parte
      return i
    })
    const pos=previas.length?indiceDe(previas[0]):estado.items.length
    estado.items=estado.items.filter(i=>!previas.includes(i))
    estado.items.splice(pos,0,...nuevas)
    estado.editingId=nuevas[0]?.id||estado.items[0]?.id||null
    for(const i of nuevas)if(!previas.includes(i)&&!i.photo&&window.biblioteca)i.recuperando=biblioteca.recuperarPrincipal(i)
    render()
  }
  // Cargar solo miniaturas aprobadas de la biblioteca local, sin consultar Brave.
  const minis=new Map()
  async function miniaturas(lista){
    if(soloArchivo)return
    const faltan=lista.flatMap(f=>f.variantes).filter(v=>!minis.has(v.clave))
    for(const v of faltan)minis.set(v.clave,null)
    for(let j=0;j<faltan.length;j+=50){
      const lote=faltan.slice(j,j+50)
      try{
        const r=await fetch('/api/biblioteca/principales?claves='+encodeURIComponent(lote.map(v=>v.clave).join(',')))
        const {principales}=await r.json()
        for(const v of lote){
          const foto=principales[v.clave]
          if(foto&&!foto.revisar&&foto.descripcion?.trim()===v.descripcion.trim())minis.set(v.clave,foto.foto_id)
        }
      }catch{ /* La selección no depende de la biblioteca. */ }
    }
    if(faltan.length)mostrarMiniaturas()
  }
  function mostrarMiniaturas(){
    for(const img of simple.querySelectorAll('img[hidden]')){
      const id=img.claves.map(k=>minis.get(k)).find(Boolean)
      if(!id)continue
      img.onerror=()=>img.remove()
      img.src='/api/biblioteca/imagen/'+encodeURIComponent(id)+'/mini'
      img.hidden=false
    }
  }
  function tarjetaSimple(f,mapa,variantes){
    const previas=[...new Set(variantes.map(v=>mapa.get(v.clave)).filter(Boolean))].sort((a,b)=>indiceDe(a)-indiceDe(b))
    const a=variantes.filter(v=>mapa.has(v.clave))
    const card=nodo(simple,'article','','opcion'+(a.length?' marcada':''))
    card.dataset.soloAgotados=String(!a.length&&variantes.every(v=>sinExistencia(v.clave)))
    const fila=nodo(card,'div','','linea')
    const foto=previas.find(i=>i.photo)?.photo
    if(foto?.src){
      const c=nodo(fila,'canvas')
      c.width=c.height=172
      const escala=Math.min(172/foto.w,172/foto.h)
      const w=foto.w*escala,h=foto.h*escala
      c.getContext('2d').drawImage(foto.src,(172-w)/2,(172-h)/2,w,h)
    }
    else{
      const img=nodo(fila,'img')
      img.hidden=true;img.alt='';img.loading='lazy'
      img.claves=(a.length?a:variantes).map(v=>v.clave)
    }
    const info=nodo(fila,'div')
    nodo(info,'h2',f.nombre)
    if(variantes.length===1&&sinExistencia(variantes[0].clave))nodo(info,'small','Sin existencia')
    nodo(info,'small',previas[0]?.unit||f.unidad||(variantes.length===1?variantes[0].clave:''))
    if(previas.some(i=>i.variantes.some(v=>!f.keys.has(v.clave))||i.familia&&i.name!==f.nombre||!i.familia&&i.variantes.length>1)){
      btn(fila,'Editar selección avanzada',()=>el('alternarVista').click())
      return
    }
    const precio=v=>{
      const i=mapa.get(v.clave)
      return i?.familia?i.variantes.find(x=>x.clave===v.clave).precio:i?.price
    }
    const distinto=desglosadas.has(f)||new Set(a.map(precio)).size>1
    const modo=preguntas.has(f)||a.length<2?'preguntar':previas[0]?.familia?'una':'varias'
    function elegir(lista,m){
      if(lista.some(v=>ocultarAgotado(v.clave)&&!mapa.has(v.clave))){
        el('incluirAgotados').focus();pintarSimple();return
      }
      const vs=lista.map(v=>({clave:v.clave,color:v.etiqueta,grupo:v.grupo,hex:'',precio:precio(v)??window.erpPorClave?.get(v.clave)?.precio??(distinto?'':precio(a[0]||v)||'')}))
      cambiar(f,previas,vs,m)
    }
    const unica=variantes.length===1, completa=a.length===variantes.length
    const etiqueta=v=>[v.etiqueta,v.grupo].filter(Boolean).join(' · ')
    if(!unica){
      const chips=nodo(info,'div','','linea')
      for(const v of variantes){
        const si=a.includes(v)
        const b=btn(chips,etiqueta(v)+(sinExistencia(v.clave)?' · Sin existencia':'')+(si?' ✓':''),()=>elegir(variantes.filter(x=>x===v?!si:a.includes(x)),modo))
        b.setAttribute('aria-pressed',si);b.title=v.clave
        const punto=document.createElement('i')
        punto.style.background=tonos[normalizar(v.etiqueta).split(' ')[0]]||'#ccc'
        b.prepend(punto)
      }
    }
    const todo=btn(fila,unica?(completa?'Quitar':'Elegir'):(completa?'Quitar todos':'Elegir todos juntos'),()=>elegir(completa?[]:variantes,'una'))
    if(!completa)todo.className=''
    if(!a.length){
      if(variantes.some(v=>window.erpPorClave?.get(v.clave)?.precio===''))nodo(card,'small','Falta precio · Puedes escribirlo al elegir.')
      return
    }
    if(a.length>1){
      const q=nodo(card,'div','','linea decision')
      nodo(q,'strong',modo==='preguntar'?'¿Cómo quieres publicarlos?':modo==='varias'?a.length+' publicaciones por separado':a.length<=6?'Los '+a.length+' juntos en una publicación':previas.length+' publicaciones agrupadas')
      if(modo!=='una')btn(q,'Juntos',()=>elegir(a,'una')).className=''
      if(modo!=='varias')btn(q,'Por separado',()=>elegir(a,'varias'))
    }
    const campos=nodo(card,'div','','linea precios')
    for(const v of distinto?a:[a[0]]){
      const lab=nodo(campos,'label',(distinto?etiqueta(v):a.length===1?'Precio':'Precio para todos')+' $ ')
      const input=nodo(lab,'input')
      input.type='number';input.min='.01';input.step='.01';input.placeholder='0.00';input.value=precio(v)
      input.oninput=()=>{
        for(const x of distinto?[v]:a)precioFila(x.clave,input.value)
        validar()
      }
    }
    if(a.length>1)btn(campos,distinto?'Usar el primer precio para todos':'Cambiar por color',()=>{
      if(distinto){
        desglosadas.delete(f)
        for(const v of a)precioFila(v.clave,precio(a[0]))
      }else desglosadas.add(f)
      pintarSimple()
    })
    if(!f.unidad){
      const unidad=nodo(nodo(campos,'label','Presentación '),'input')
      unidad.placeholder='Ej. Por pieza';unidad.value=previas[0].unit
      unidad.oninput=()=>{for(const i of previas){i.unit=unidad.value;cambioComercial(i)}validar()}
    }
  }
  let ultimoFiltroExistencia
  function pintarSimple(){
    if(estado.paso!==0||simple.hidden)return
    validar()
    const incluir=el('incluirAgotados').checked
    const cambioFiltro=incluir!==ultimoFiltroExistencia
    ultimoFiltroExistencia=incluir
    if(!cambioFiltro&&simple.contains(document.activeElement)&&document.activeElement.tagName==='INPUT')return
    const q=normalizar(el('buscarSimple').value.trim())
    const mapa=new Map()
    for(const i of estado.items)for(const v of i.variantes)mapa.set(v.clave,i)
    simple.replaceChildren()
    const opciones=new Map()
    for(const f of grupos){
      const vs=f.variantes.filter(v=>!ocultarAgotado(v.clave)||mapa.has(v.clave))
      if(!vs.length)continue
      const coincide=!q||preguntas.has(f)||normalizar(f.nombre+' '+f.unidad).includes(q)||
        vs.some(v=>normalizar([v.clave,v.descripcion,v.grupo,window.erpPorClave?.get(v.clave)?.categoria].join(' ')).includes(q))
      if(coincide)opciones.set(f,vs)
    }
    const lista=[...opciones.keys()]
    const visibles=lista.slice(0,60)
    for(const f of lista)if(!visibles.includes(f)&&f.variantes.some(v=>mapa.has(v.clave)))visibles.push(f)
    for(const f of visibles)tarjetaSimple(f,mapa,opciones.get(f))
    mostrarMiniaturas()
    miniaturas(visibles)
    if(!lista.length)nodo(simple,'p','Sin coincidencias. Prueba con otro nombre o clave.')
    if(lista.length>60)nodo(simple,'p','Mostrando 60 resultados. Escribe más para afinar la búsqueda.')
    if(q)btn(simple,'Ver todo el catálogo',()=>{el('buscarSimple').value='';pintarSimple()})
  }
  el('buscarSimple').oninput=pintarSimple
  el('alternarVista').onclick=()=>{
    if(preguntas.size){
      el('buscarSimple').value='';pintarSimple()
      simple.querySelector('.decision button:not(.sec)')?.focus()
      return
    }
    avanzado.hidden=!avanzado.hidden
    simple.hidden=el('entradaSimple').hidden=!avanzado.hidden
    el('alternarVista').textContent=simple.hidden?'Volver a selección sencilla':'Opciones avanzadas'
    el('ir_fotos').disabled=false
    renderTabla()
  }
  el('pasos').addEventListener('click',e=>{
    if(estado.paso===0&&!simple.hidden&&el('ir_fotos').disabled&&e.target.closest('[data-paso]'))e.stopImmediatePropagation()
  },true)
  indexar();vista(false);recuperar()
  return {actualizar,vista,editar,dibujar,completarFotos}
})()
