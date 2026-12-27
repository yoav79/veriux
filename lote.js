/* ------------------------------------------------------------------
   Sesión persistente de búsqueda de fotografías (U02C.1-R01B.2A).

   El servicio local (FastAPI + SQLite) es la autoridad del estado del
   lote; esta interfaz solo lo representa y pide acciones. El navegador
   no guarda el estado del lote: al recargar la página se recupera del
   servidor.

   Requiere el servicio local (iniciar.sh / iniciar.bat).
------------------------------------------------------------------- */
(function(){
  'use strict'
  const V=window.ventana
  const conServicio=location.protocol==='http:'||location.protocol==='https:'
  const SONDEO=3000

  const ETIQUETAS={
    lote:{READY:'Listo para comenzar',ACTIVE:'Búsqueda en curso',PAUSED:'Búsqueda pausada',
          COMPLETED:'Búsqueda terminada',CANCELLED:'Búsqueda cancelada'},
    producto:{PENDING:'Pendiente',SEARCHING:'Buscando',CAPTURED:'Fotografía recibida',
              REUSED:'Fotografía recuperada',SKIPPED:'Omitido'}
  }

  let lote=null        // estado del servidor (única fuente de verdad)
  let ocupado=false    // evita solicitudes duplicadas
  let cargando=false   // evita sondeos superpuestos
  let temporizador=null
  let decisionResuelta=false
  const filas=new Map()// clave -> fila ya construida

  const el=id=>document.getElementById(id)

  async function pedir(ruta,opciones){
    const respuesta=await fetch(ruta,opciones)
    let cuerpo={}
    try{cuerpo=await respuesta.json()}catch(e){cuerpo={}}
    if(!respuesta.ok)throw new Error(cuerpo.error||('Error '+respuesta.status))
    return cuerpo
  }
  function mensaje(txt){const e=el('lote_mensaje');if(e)e.textContent=txt}

  /* ---------------------- datos del servidor ---------------------- */
  async function cargar(id){
    lote=await pedir('/api/lote/'+encodeURIComponent(id))
    mostrar()
  }
  async function vigente(){
    const d=await pedir('/api/lote/vigente')
    return d.lote||null
  }
  async function consultasDe(items){
    const d=await pedir('/api/consultas',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({productos:items.map(i=>[i.key,i.origName||''])})})
    const mapa=new Map()
    ;(d.consultas||[]).forEach(c=>mapa.set(c.clave,c.consulta||''))
    return mapa
  }

  /* ---------------------- consultas editadas por Vero ---------------------- */
  function consultaEditada(clave){
    const grupos=document.querySelectorAll('.grupo')
    for(const g of grupos){
      if(g.dataset.clave===clave){
        const i=g.querySelector('.bs-consulta')
        if(i)return i.value.trim()
      }
    }
    return ''
  }
  function consultaDe(item,mapa){
    return consultaEditada(item.key)||mapa.get(item.key)||item.origName||''
  }

  /* ---------------------- bandeja y lote ---------------------- */
  function clavesBandeja(){return V.estado.items.map(i=>i.key)}
  function difiere(){
    if(!lote)return false
    const a=(lote.productos||[]).map(p=>p.clave)
    const b=clavesBandeja()
    if(!b.length)return false
    return a.length!==b.length||a.some((c,i)=>c!==b[i])
  }

  /* ---------------------- pintado ---------------------- */
  function mostrar(){
    el('panel_lote').hidden=false
    pintar()
    arrancarSondeo()
  }
  function pintar(){
    if(!lote)return
    const r=lote.resumen||{}
    el('lote_estado').textContent=ETIQUETAS.lote[lote.estado]||lote.estado
    el('panel_lote').dataset.loteId=lote.lote_id||''
    el('lote_total').textContent=r.total||0
    el('lote_reusadas').textContent=r.reutilizados||0
    el('lote_pendientes').textContent=r.pendientes||0
    el('lote_capturadas').textContent=r.capturados||0
    el('lote_omitidas').textContent=r.omitidos||0
    el('lote_actual').textContent=(r.producto_actual&&r.producto_actual.clave)||'—'
    el('lote_avance').textContent=(r.porcentaje_avance||0)+'%'
    el('lote_barra').style.width=(r.porcentaje_avance||0)+'%'
    el('lote_texto').textContent=(r.cerrados||0)+' de '+(r.total||0)+' publicaciones resueltas'
    el('lote_decision').hidden=!difiere()||decisionResuelta
    pintarLista()
    fijarBotones()
  }
  function pintarLista(){
    const caja=el('lote_lista')
    const productos=lote.productos||[]
    // quitar las filas de productos que ya no están
    filas.forEach((f,clave)=>{
      if(!productos.some(p=>p.clave===clave)){f.cuerpo.remove();filas.delete(clave)}
    })
    productos.forEach(p=>{
      const f=filaDe(p)
      f.estado.textContent=ETIQUETAS.producto[p.estado]||p.estado
      f.estado.className='estado-bs '+(p.estado==='CAPTURED'?'ok':p.estado==='REUSED'?'aviso':
        p.estado==='SKIPPED'?'vacio':p.estado==='SEARCHING'?'buscando':'')
      f.omitir.hidden=!(lote.estado==='ACTIVE'&&(p.estado==='PENDING'||p.estado==='SEARCHING'))
      f.revisar.hidden=p.estado!=='CAPTURED'
      f.guardar.hidden=!(p.estado==='PENDING'||p.estado==='SEARCHING')
      f.input.disabled=!(p.estado==='PENDING'||p.estado==='SEARCHING')
      if(!f.sucio&&document.activeElement!==f.input&&f.input.value!==(p.consulta||'')){
        f.input.value=p.consulta||''
      }
    })
  }
  function filaDe(p){
    let f=filas.get(p.clave)
    if(f)return f
    const cuerpo=document.createElement('div')
    cuerpo.className='lote-fila'
    const clave=document.createElement('b')
    clave.className='lote-clave'
    clave.textContent=p.clave
    const desc=document.createElement('span')
    desc.className='lote-desc'
    desc.textContent=p.descripcion||''
    const estado=document.createElement('span')
    estado.className='estado-bs'
    const input=document.createElement('input')
    input.type='text'
    input.maxLength=200
    input.placeholder='Consulta de búsqueda'
    input.setAttribute('aria-label','Consulta de búsqueda de '+p.clave)
    const guardar=document.createElement('button')
    guardar.type='button'
    guardar.className='sec'
    guardar.textContent='Guardar consulta'
    const omitir=document.createElement('button')
    omitir.type='button'
    omitir.className='sec'
    omitir.textContent='Omitir'
    const revisar=document.createElement('button')
    revisar.type='button'
    revisar.className='sec'
    revisar.textContent='Revisar fotografía'
    const acciones=document.createElement('span')
    acciones.className='lote-acciones'
    acciones.appendChild(guardar)
    acciones.appendChild(omitir)
    acciones.appendChild(revisar)
    cuerpo.appendChild(clave)
    cuerpo.appendChild(desc)
    cuerpo.appendChild(estado)
    cuerpo.appendChild(input)
    cuerpo.appendChild(acciones)
    el('lote_lista').appendChild(cuerpo)

    const nueva={cuerpo,estado,input,guardar,omitir,revisar,sucio:false}
    input.addEventListener('input',()=>{nueva.sucio=true})
    guardar.onclick=()=>accion(()=>guardarConsulta(p.clave,input.value))
    omitir.onclick=()=>accion(()=>omitir(p.clave))
    revisar.onclick=()=>revisarPendientes(p.clave)
    filas.set(p.clave,nueva)
    return nueva
  }
  function fijarBotones(){
    const activo=lote&&lote.estado==='ACTIVE'
    const listo=lote&&lote.estado==='READY'
    const pausado=lote&&lote.estado==='PAUSED'
    const vivo=lote&&(lote.estado==='READY'||lote.estado==='ACTIVE'||lote.estado==='PAUSED')
    el('lote_iniciar').hidden=!listo
    el('lote_pausar').hidden=!activo
    el('lote_continuar').hidden=!pausado
    el('lote_cancelar').hidden=!vivo
    el('lote_iniciar').disabled=ocupado
    el('lote_pausar').disabled=ocupado
    el('lote_continuar').disabled=ocupado
    el('lote_cancelar').disabled=ocupado
    el('lote_revisar').disabled=ocupado
    el('lote_seguir').disabled=ocupado
    el('lote_reemplazar').disabled=ocupado
    el('lote_volver').disabled=ocupado
  }

  /* ---------------------- acciones ---------------------- */
  async function accion(fn){
    if(ocupado)return
    ocupado=true
    fijarBotones()
    try{await fn()}catch(err){mensaje('No se pudo completar la acción: '+err.message)}
    finally{ocupado=false;fijarBotones()}
  }
  async function operacion(accionServidor,texto){
    lote=await accionServidor()
    mostrar()
    mensaje(texto)
  }
  async function guardarConsulta(clave,texto){
    const d=await pedir('/api/lote/'+encodeURIComponent(lote.lote_id)+'/consulta',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({clave:clave,consulta:(texto||'').trim()})})
    lote=d
    const f=filas.get(clave)
    if(f)f.sucio=false
    pintar()
    mensaje('Consulta guardada para '+clave+'.')
  }
  async function omitir(clave){
    const d=await pedir('/api/lote/'+encodeURIComponent(lote.lote_id)+'/omitir',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({clave:clave})})
    lote=d
    pintar()
    mensaje('Se omitió '+clave+'.')
  }
  function revisarPendientes(clave){
    if(!window.biblioteca||!window.biblioteca.buscar)return
    el('bib_clave').value=clave||''
    el('bib_filtro').value='pendientes'
    window.biblioteca.buscar()
    const p=el('panel_biblioteca')
    if(p)p.scrollIntoView({behavior:'smooth',block:'start'})
  }

  /* ---------------------- creación y recuperación ---------------------- */
  async function aplicarRecuperadas(){
    if(!window.biblioteca||!window.biblioteca.recuperarPrincipal)return
    for(const p of (lote.productos||[])){
      if(p.estado!=='REUSED')continue
      const item=V.estado.items.find(i=>i.key===p.clave)
      if(item)await window.biblioteca.recuperarPrincipal(item)
    }
  }
  async function crearLote(){
    const items=V.estado.items
    const mapa=await consultasDe(items)
    const productos=items.map(i=>({
      clave:i.key,
      descripcion:i.origName||'',
      consulta:consultaDe(i,mapa)}))
    lote=await pedir('/api/lote/crear',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({productos:productos})})
    decisionResuelta=false
    mostrar()
    await aplicarRecuperadas()
    mensaje('Búsqueda creada con '+productos.length+' publicación(es). Iníciala cuando quieras.')
  }
  async function buscarPendientes(){
    if(!conServicio){
      mensaje('El servicio local no está disponible. Ejecuta iniciar.sh (Windows: iniciar.bat) y abre la dirección que aparece.')
      return
    }
    if(!V.estado.items.length){
      mensaje('La bandeja está vacía. Agrega al menos una publicación para buscar sus fotografías.')
      return
    }
    await accion(async()=>{
      const v=await vigente()
      if(v){
        lote=v
        mostrar()
        mensaje(difiere()
          ?'La bandeja cambió desde que se creó esta búsqueda. Elige qué quieres hacer.'
          :'Había una búsqueda pendiente. Se recuperó su avance.')
        return
      }
      await crearLote()
    })
  }
  async function cancelarAnterior(){
    if(!confirm('Se cancelará la búsqueda anterior. ¿Continuar?'))return
    await accion(async()=>{
      await pedir('/api/lote/'+encodeURIComponent(lote.lote_id)+'/cancelar',{method:'POST'})
      lote=null
      filas.clear()
      el('lote_lista').innerHTML=''
      await crearLote()
    })
  }

  /* ---------------------- sincronización ---------------------- */
  function pararSondeo(){
    if(temporizador){clearInterval(temporizador);temporizador=null}
  }
  function arrancarSondeo(){
    pararSondeo()
    if(!lote||lote.estado!=='ACTIVE')return
    temporizador=setInterval(()=>{if(document.visibilityState==='visible')refrescar()},SONDEO)
  }
  async function refrescar(){
    if(cargando||ocupado||!lote)return
    cargando=true
    try{
      const d=await pedir('/api/lote/'+encodeURIComponent(lote.lote_id))
      lote=d
      pintar()
      arrancarSondeo()
      if((el('lote_mensaje').textContent||'').startsWith('No se pudo'))
        mensaje('Conexión recuperada: el avance vuelve a actualizarse.')
    }catch(err){
      mensaje('No se pudo actualizar el avance. Se conserva el último estado conocido.')
    }finally{cargando=false}
  }

  /* ---------------------- arranque ---------------------- */
  async function recuperarAlAbrir(){
    if(!conServicio)return
    try{
      const v=await vigente()
      if(v){
        lote=v
        mostrar()
        mensaje('Había una búsqueda de fotografías pendiente. Se recuperó su avance; puedes continuarla cuando quieras.')
        await aplicarRecuperadas()
      }
    }catch(err){
      mensaje('No se pudo recuperar la búsqueda anterior: '+err.message)
    }
  }

  function sinServicio(){
    const b=el('bs_ext')
    if(b){b.disabled=true;b.title='Requiere el servicio local'}
    mensaje('El servicio local no está disponible: ejecuta iniciar.sh (Windows: iniciar.bat).')
  }

  document.getElementById('lote_iniciar').onclick=()=>accion(()=>operacion(
    ()=>pedir('/api/lote/'+encodeURIComponent(lote.lote_id)+'/iniciar',{method:'POST'}),
    'Búsqueda iniciada.'))
  document.getElementById('lote_pausar').onclick=()=>accion(()=>operacion(
    ()=>pedir('/api/lote/'+encodeURIComponent(lote.lote_id)+'/pausar',{method:'POST'}),
    'Búsqueda pausada.'))
  document.getElementById('lote_continuar').onclick=()=>accion(()=>operacion(
    ()=>pedir('/api/lote/'+encodeURIComponent(lote.lote_id)+'/continuar',{method:'POST'}),
    'Búsqueda reanudada.'))
  document.getElementById('lote_cancelar').onclick=()=>accion(()=>{
    if(!confirm('Se cancelará la búsqueda de fotografías. ¿Continuar?'))return
    return operacion(
      ()=>pedir('/api/lote/'+encodeURIComponent(lote.lote_id)+'/cancelar',{method:'POST'}),
      'Búsqueda cancelada.')
  })
  document.getElementById('lote_revisar').onclick=()=>revisarPendientes('')
  document.getElementById('lote_cerrar').onclick=()=>{
    el('panel_lote').hidden=true
    pararSondeo()
  }
  document.getElementById('lote_seguir').onclick=()=>{
    decisionResuelta=true
    el('lote_decision').hidden=true
    mensaje('Continúas con la búsqueda anterior.')
  }
  document.getElementById('lote_reemplazar').onclick=()=>cancelarAnterior()
  document.getElementById('lote_volver').onclick=()=>{
    el('lote_decision').hidden=true
    el('panel_lote').hidden=true
    pararSondeo()
  }
  document.addEventListener('visibilitychange',()=>{
    if(document.visibilityState==='visible')refrescar()
    else pararSondeo()
  })
  window.addEventListener('focus',()=>refrescar())

  window.loteUI={buscarPendientes:buscarPendientes,recuperar:recuperarAlAbrir}

  if(!conServicio)sinServicio()
  else recuperarAlAbrir()
})()
