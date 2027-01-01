// Las sugerencias viven fuera de la bandeja hasta que Vero las acepta.
window.fotosBrave=(()=>{
  const datos=new WeakMap(), dialogo=el('elegir'), seguir=el('ir_revision')
  let actualDialogo, guardando=false, cola=Promise.resolve(), bloqueo=''
  const ficha=i=>{
    if(!datos.has(i))datos.set(i,{q:i.consulta||i.origName, fotos:[], aviso:'', intento:false})
    return datos.get(i)
  }
  const proxy=url=>'/api/imagen?url='+encodeURIComponent(url)
  const foto=i=>ficha(i).propuesta||i.photo
  const pendiente=i=>ficha(i).propuesta||i.photo&&i.porGuardar===i.photo
  function boton(caja,texto,accion,sec=true){
    const b=document.createElement('button')
    b.type='button';b.textContent=texto;b.className=sec?'sec':''
    b.onclick=accion;b.disabled=guardando;caja.append(b)
    return b
  }
  async function post(url,body,headers={'Content-Type':'application/json'}){
    const r=await fetch(url,{method:'POST',body,headers})
    if(!r.ok)throw Error('No se pudo guardar. Revisa el servicio local.')
    return r.json()
  }
  async function cargar(f){
    for(const url of new Set([f.original,f.thumb].filter(Boolean))){
      try{
        const r=await fetch(proxy(url),{signal:AbortSignal.timeout(11000)})
        if(!r.ok)continue
        const blob=await r.blob()
        const p=await cargarFoto(new File([blob],'brave',{type:blob.type}))
        return {...p,blob,fuente:f.fuente}
      }catch{}
    }
    throw Error('Imagen inaccesible. Elige otra.')
  }
  async function elegir(i,f){
    const d=ficha(i), turno=++i.tok
    d.cargando=true;d.aviso='Cargando foto…';pintar()
    try{
      const p=await cargar(f)
      if(turno===i.tok){d.propuesta=p;d.aviso=''}
    }catch(e){d.aviso=e.message}
    finally{d.cargando=false;pintar()}
  }
  function buscar(i,manual=false){
    const d=ficha(i)
    if(d.buscando)return
    d.intento=true;d.buscando=true;d.aviso='Buscando…'
    cola=cola.then(async()=>{
      try{
        await i.recuperando
        if(!estado.items.includes(i)||estado.paso!==1||(!manual&&i.photo)){
          d.intento=false;d.aviso='';return
        }
        if(manual)bloqueo=''
        if(bloqueo){d.aviso=bloqueo;return}
        const r=await fetch('/api/brave/buscar',{method:'POST',headers:{'X-Veriux':'fotos','Content-Type':'application/json'},body:JSON.stringify({q:d.q})})
        const j=await r.json()
        if(!r.ok||j.error){
          d.aviso=j.error||'Brave no disponible'
          if([200,403,412,429,503].includes(r.status))bloqueo=d.aviso
          return
        }
        d.fotos=j.fotos;d.aviso=d.fotos.length?'':'Sin resultados. Cambia la búsqueda.'
        if(d.fotos.length&&!manual&&!i.photo&&!d.propuesta)void elegir(i,d.fotos[0])
      }catch{d.aviso='Sin conexión. Sube una foto o reintenta.'}
      finally{d.buscando=false;pintar();if(dialogo.open&&actualDialogo===i)opciones(i)}
    })
  }
  // La selección y los ajustes son un borrador local al diálogo de este producto.
  let sesion=null
  dialogo.addEventListener('close',()=>{
    sesion=null
    dialogo.querySelector('form').hidden=false
    dialogo.querySelector('.acciones-componer')?.remove()
  })
  function editor(s){
    const lista=dialogo.querySelector('.opciones'), aviso=dialogo.querySelector('p')
    lista.replaceChildren()
    s.barra.replaceChildren()
    dialogo.querySelector('form').hidden=true
    const piezas=[...s.elegidas.values()]
    const imagen=familias.collage(piezas.map(x=>x.foto),Math.min(s.columnas,piezas.length))
    imagen.src.style.cssText='width:100%;height:auto;grid-column:1/-1'
    imagen.src.setAttribute('aria-label','Vista previa de la composición')
    lista.append(imagen.src)
    aviso.textContent='Revisa la imagen y ajusta el orden antes de usarla.'
    const label=document.createElement('label'), columnas=document.createElement('select')
    label.textContent='Columnas '
    for(let n=1;n<=piezas.length;n++)columnas.add(new Option(String(n),String(n)))
    columnas.value=String(Math.min(s.columnas,piezas.length))
    columnas.onchange=()=>{s.columnas=Number(columnas.value);editor(s)}
    label.append(columnas);s.barra.append(label)
    piezas.forEach((pieza,j)=>{
      const grupo=document.createElement('div'), mini=new Image()
      mini.alt='Foto '+(j+1);mini.src=proxy(pieza.resultado.thumb||pieza.resultado.original)
      grupo.append(mini);lista.append(grupo)
      function mover(delta){
        const nueva=piezas.slice(), k=j+delta
        ;[nueva[j],nueva[k]]=[nueva[k],nueva[j]]
        s.elegidas=new Map(nueva.map(p=>[p.id,p]));editor(s)
      }
      boton(grupo,'Anterior',()=>mover(-1)).disabled=j===0
      boton(grupo,'Siguiente',()=>mover(1)).disabled=j===piezas.length-1
      boton(grupo,'Quitar',()=>{s.elegidas.delete(pieza.id);editor(s)}).disabled=piezas.length<=2
    })
    boton(s.barra,'Volver a fotos',()=>{s.fase='seleccion';opciones(s.item)})
    boton(s.barra,'Usar composición',()=>{
      const i=s.item,d=ficha(i)
      i.tok++;d.propuesta=imagen;d.aviso='';i.confirmed=false
      dialogo.close();pintar()
    },false)
  }
  async function preparar(s){
    s.fase='cargando'
    opciones(s.item)
    try{
      await Promise.all([...s.elegidas.values()].map(async p=>{
        if(!p.foto)p.foto=await cargar(p.resultado)
      }))
      if(sesion!==s||!dialogo.open)return
      s.fase='revision';s.columnas=Math.min(3,s.elegidas.size);editor(s)
    }catch{
      if(sesion!==s||!dialogo.open)return
      s.fase='seleccion';opciones(s.item)
      dialogo.querySelector('p').textContent='Una foto no se pudo cargar. Quita esa opción o elige otra.'
    }
  }
  function opciones(i){
    actualDialogo=i
    const d=ficha(i), form=dialogo.querySelector('form'), campo=form.querySelector('input')
    dialogo.querySelector('h2').textContent=i.name||i.origName
    if(!dialogo.open){
      campo.value=d.q
      const barra=document.createElement('div')
      barra.className='acciones acciones-componer'
      dialogo.append(barra)
      sesion={item:i,elegidas:new Map(),fase:'seleccion',barra}
    }
    const s=sesion
    if(!s||s.item!==i||s.fase==='revision')return
    const multiple=!!i.familia||i.variantes?.length>1
    const cargando=s.fase==='cargando'
    form.hidden=false
    s.barra.replaceChildren()
    form.querySelector('button').disabled=d.buscando||cargando
    form.onsubmit=e=>{
      e.preventDefault()
      if(cargando||!campo.value.trim())return
      d.q=campo.value.trim();d.fotos=[];buscar(i,true);opciones(i)
    }
    dialogo.querySelector('p').textContent=d.aviso||'Elige la foto que corresponde al producto.'
    const lista=dialogo.querySelector('.opciones')
    lista.replaceChildren()
    d.fotos.forEach((f,k)=>{
      const id=f.original||f.thumb, marcada=s.elegidas.has(id)
      const b=boton(lista,'',()=>{
        if(!multiple){dialogo.close();elegir(i,f);return}
        if(marcada)s.elegidas.delete(id)
        else s.elegidas.set(id,{id,resultado:f})
        opciones(i)
      })
      if(multiple){
        b.setAttribute('aria-pressed',String(marcada))
        b.textContent=marcada?'✓ Seleccionada':'Seleccionar'
        b.disabled=cargando||(!marcada&&s.elegidas.size>=6)
      }
      const img=new Image()
      img.alt='Opción '+(k+1);img.src=proxy(f.thumb)
      b.append(img)
    })
    if(multiple){
      const n=s.elegidas.size
      dialogo.querySelector('p').textContent=cargando?'Cargando las fotos seleccionadas…':
        (d.aviso?d.aviso+' · ':'')+n+' de 6 seleccionadas. Puedes buscar otro color.'
      if(n===1)boton(s.barra,'Usar esta foto',()=>{
        const f=[...s.elegidas.values()][0].resultado;dialogo.close();elegir(i,f)
      })
      boton(s.barra,'Combinar seleccionadas',()=>preparar(s),false).disabled=cargando||n<2
      if(n)boton(s.barra,'Limpiar selección',()=>{s.elegidas.clear();opciones(i)}).disabled=cargando
    }
    if(!dialogo.open)dialogo.showModal()
  }
  async function aprobar(items,avanzar){
    if(guardando)return
    guardando=true;pintar()
    try{
      for(const i of items){
        if(!pendiente(i))continue
        const d=ficha(i), p=foto(i)
        if(!p||!estado.items.includes(i))return
        d.aviso='Guardando…';pintar()
        try{
          if(!i.familia&&i.variantes.length===1){
            const blob=p.blob||await new Promise(resolve=>d.canvas.toBlob(resolve))
            const h={'x-veriux-clave':i.key,'x-veriux-descripcion':i.origName.replace(/[^ -ÿ]/g,' '),
              'x-veriux-procedencia':p.blob?'brave':'archivo'}
            if(p.fuente)h['x-veriux-url']=new URL(p.fuente).href
            const r=await post('/api/biblioteca/guardar',blob,h)
            const body=JSON.stringify({clave:i.key,foto_id:r.foto.id})
            for(const accion of ['aprobar','principal'])await post('/api/biblioteca/'+accion,body)
          }
          if(p!==foto(i))return
          if(d.propuesta){liberarFoto(i);i.photo=p;i.confirmed=false;d.propuesta=null}
          i.porGuardar=null;d.aviso=''
        }catch{d.aviso='No se guardó. Revisa la conexión o sube otra foto.';return}
      }
      if(avanzar&&estado.paso===1&&estado.items.every(i=>i.photo&&!pendiente(i)))irA(2)
    }finally{guardando=false;render()}
  }
  function pintar(){
    if(estado.paso!==1)return
    const items=estado.items, grid=el('mosaico'), panel=el('paso2')
    panel.querySelector('h1').textContent='Revisa las fotografías'
    panel.querySelector('.nota').textContent='Comprueba color, marca y presentación. Si todas coinciden, apruébalas juntas.'
    panel.querySelector('.split').hidden=true
    el('foto_resumen').textContent=items.filter(i=>foto(i)&&!pendiente(i)).length+' de '+items.length+' listas'
    grid.hidden=false;grid.className='mosaico';grid.replaceChildren()
    el('foto_resumen').after(grid)
    for(const i of items){
      const d=ficha(i), p=foto(i), lista=p&&!pendiente(i)
      if(!p&&!d.intento)buscar(i)
      if(!estado.fotoId||!items.some(x=>x.id===estado.fotoId))estado.fotoId=i.id
      const card=document.createElement('article')
      card.className=lista?'listo':''
      card.innerHTML='<small></small><b></b><canvas></canvas><small role="status"></small>'
      card.querySelector('small').textContent=i.familia?i.variantes.map(v=>v.clave).join(" · "):i.key
      card.querySelector('b').textContent=i.name||i.origName
      const c=d.canvas=card.querySelector('canvas')
      if(p){c.width=p.w;c.height=p.h;c.getContext('2d').drawImage(p.src,0,0)}
      card.querySelector('[role=status]').textContent=d.aviso||(lista?'✓ Lista':p&&Math.max(p.w,p.h)<640?'Baja resolución':'Por revisar')
      if(p?.fuente){
        const a=document.createElement('a')
        a.href=p.fuente;a.target='_blank';a.rel='noopener noreferrer';a.textContent='Ver fuente';card.append(a)
      }
      if(!lista)boton(card,'Correcta',()=>aprobar([i],false),false).disabled=guardando||!p||d.cargando
      boton(card,'Ver otras',()=>{if(!d.fotos.length&&!d.buscando)buscar(i,true);opciones(i)}).disabled=guardando||d.cargando
      if(i.familia){
        const usar=p=>{i.tok++;d.propuesta=p;d.aviso='';i.confirmed=false;pintar()}
        if(i.composicion&&i.composicion!==p){
          boton(card,'Volver a la composición',()=>usar(i.composicion)).disabled=guardando||d.cargando
        }
        boton(card,'Combinar fotos',()=>familias.completarFotos(i,usar)).disabled=guardando||d.cargando
      }
      boton(card,'Subir foto',()=>{
        const input=document.createElement('input')
        input.type='file';input.accept='image/jpeg,image/png,image/webp'
        input.onchange=()=>subir(i,input.files[0]);input.click()
      })
      card.onclick=()=>{estado.fotoId=i.id;grid.querySelectorAll('article').forEach(a=>a.classList.toggle('activa',a===card))}
      if(estado.fotoId===i.id)card.classList.add('activa')
      grid.append(card)
    }
    seguir.textContent=guardando?'Guardando…':items.some(pendiente)?'Aprobar todas y continuar →':'Continuar →'
    seguir.disabled=guardando||!items.length||items.some(i=>!foto(i)||ficha(i).cargando)
    seguir.onclick=()=>aprobar([...items],true)
  }
  async function subir(i,file){
    if(!file||guardando)return
    const previa=i.photo
    await aplicarFoto(i,file)
    if(previa!==i.photo){const d=ficha(i);d.propuesta=null;d.aviso='';pintar()}
  }
  return {pintar,subir,ocupado:()=>guardando, pendiente}
})()
