// Gestión local del historial desde el paso 1 y la revisión.
window.historial=(()=>{
  const modal=el('archivoPublicaciones'),contenido=el('archivoContenido')
  const mensaje=el('archivoEstado'),local=location.protocol!=='file:'
  const versiones=new WeakMap(), tareas=new Set()
  let pagina=0, generacion=0
  async function pedir(url,opciones){
    const r=await fetch('/api/publicaciones'+url,opciones)
    if(!r.ok)throw Error('No se pudo completar la operación. Comprueba el servicio local.')
    return r.json()
  }
  function crear(p,t,texto){
    const e=document.createElement(t)
    e.textContent=texto||''
    p.append(e)
    return e
  }
  function archivar(i,dibujar){
    if(!local||!logo.naturalWidth||!completo(i))return
    const firma=JSON.stringify([i.name,i.price,i.unit,i.plantilla,i.estilo,i.condicionVenta,i.coloresDisponibles,i.sticker,i.pagina,i.paginas,i.variantes])
    const previa=versiones.get(i)
    if(previa?.firma===firma&&previa.foto===i.photo&&previa.estado!=='error')return
    const version={firma,foto:i.photo,id:previa?.estado==='error'&&previa.firma===firma&&previa.foto===i.photo?previa.id:crypto.randomUUID(),estado:'guardando'}
    versiones.set(i,version)
    const c=dibujar(i,1080)
    if(!c.valido){versiones.delete(i);return}
    const meta={nombre:i.name,claves:i.variantes.map(v=>v.clave)}
    const tarea=(async()=>{
      try{
        const png=await new Promise(resolve=>c.toBlob(resolve,'image/png'))
        if(!png)throw Error()
        await pedir('/'+version.id,{method:'POST',headers:{'X-Veriux':'publicaciones',
          'X-Diseno':encodeURIComponent(JSON.stringify(meta))},body:png})
        version.estado='guardada'
      }catch{
        version.estado='error'
        msg('No se guardó el diseño en Mis publicaciones. Abre el historial para reintentar.')
      }finally{c.width=0}
    })()
    tareas.add(tarea);tarea.finally(()=>tareas.delete(tarea))
  }
  function abrir(titulo){
    ++generacion
    el('archivoTitulo').textContent=titulo
    contenido.replaceChildren();mensaje.textContent=''
    if(!modal.open)modal.showModal()
  }
  async function mostrar(){
    abrir('Mis publicaciones')
    const turno=generacion
    if(estado.paso===2)revision.pintar()
    mensaje.textContent='Cargando publicaciones…'
    try{
      await Promise.all([...tareas])
      const registros=await pedir('?offset='+pagina)
      if(turno!==generacion)return
      mensaje.textContent=estado.items.some(i=>versiones.get(i)?.estado==='error')?'Hay diseños pendientes de guardar. Comprueba el servicio local.':registros.length?'Marca cada diseño cuando lo hayas publicado.':'Todavía no hay diseños en esta página.'
      for(const r of registros){
        const fila=crear(contenido,'article'), enlace=crear(fila,'a'),img=crear(enlace,'img')
        enlace.href='/api/publicaciones/'+r.id+'/imagen';enlace.target='_blank';enlace.rel='noopener'
        img.src=enlace.href+'?miniatura=true';img.width=76;img.alt='Ampliar '+r.nombre;img.loading='lazy'
        const info=crear(fila,'div')
        crear(info,'b',r.nombre)
        const fecha=t=>new Date(t*1000).toLocaleDateString('es-MX')
        crear(info,'p',r.publicada?'Publicada el '+fecha(r.publicada):'Creada el '+fecha(r.creada))
        if(!r.publicada){
          const b=crear(info,'button','Ya la publiqué')
          b.onclick=async()=>{
            b.disabled=true
            try{await pedir('/'+r.id+'/publicar',{method:'POST',headers:{'X-Veriux':'publicaciones'}});await mostrar()}
            catch(e){mensaje.textContent=e.message;b.disabled=false}
          }
        }
      }
      if(pagina>0)crear(contenido,'button','Anterior').onclick=()=>{pagina-=25;mostrar()}
      if(registros.length===25)crear(contenido,'button','Siguiente').onclick=()=>{pagina+=25;mostrar()}
    }catch(e){if(turno===generacion)mensaje.textContent=e.message}
  }
  async function sugerir(){
    abrir('Elegir productos por categoría')
    const turno=generacion
    const catalogo=window.erpPorClave
    if(!catalogo){mensaje.textContent='Carga primero tu lista en Configuración → Actualizar catálogo.';return}
    try{
      const {fechas,desde}=await pedir('/usadas')
      if(turno!==generacion)return
      const opciones=crear(contenido,'select')
      opciones.setAttribute('aria-label','Categoría')
      const categorias=[...new Set([...catalogo.values()].map(r=>r.categoria))].sort()
      for(const categoria of categorias)opciones.add(new Option(categoria,categoria))
      const agregar=crear(contenido,'button'), limite=MAX-estado.items.length
      const enTanda=new Set(estado.items.flatMap(i=>i.variantes.map(v=>v.clave)))
      let candidatos=[]
      function actualizar(){
        const ultima=k=>Object.hasOwn(fechas,k)?fechas[k]:0
        candidatos=[...catalogo.values()].filter(r=>r.existencia!==0&&r.categoria===opciones.value&&Number(r.precio)>0&&!enTanda.has(r.clave)&&ultima(r.clave)<=desde)
        candidatos.sort((a,b)=>ultima(a.clave)-ultima(b.clave)||a.clave.localeCompare(b.clave))
        candidatos=candidatos.slice(0,limite)
        agregar.disabled=!candidatos.length
        agregar.textContent='Agregar '+candidatos.length+' a mi selección'
        mensaje.textContent=!limite?'Tu tanda ya tiene 10 publicaciones.':candidatos.length?'Se excluyen las claves publicadas en los últimos 30 días. Puedes ajustar la selección antes de continuar.':'No quedan sugerencias con precio en esta categoría. Puedes elegir productos manualmente.'
      }
      opciones.onchange=actualizar;actualizar()
      agregar.onclick=()=>{
        agregar.disabled=true
        for(const r of candidatos)alternarProducto(r.clave,true)
        el('buscarSimple').value='';modal.close();render()
      }
    }catch(e){mensaje.textContent=e.message}
  }
  const historial=()=>{pagina=0;mostrar()}
  el('verArchivo').onclick=()=>{cerrarAjustes();historial()}
  el('archivoRevision').onclick=historial
  el('categoriaDia').onclick=sugerir
  el('archivoCerrar').onclick=()=>modal.close()
  if(!local)for(const id of ['verArchivo','archivoRevision','categoriaDia'])el(id).hidden=true
  return {archivar}
})()
