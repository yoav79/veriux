// Gestión local del historial desde el paso 1 y la revisión.
window.historial=(()=>{
  const modal=el('archivoPublicaciones'),contenido=el('archivoContenido')
  const mensaje=el('archivoEstado'),local=location.protocol!=='file:'
  const versiones=new WeakMap(), tareas=new Set()
  let pagina=0, generacion=0
  async function pedir(url,opciones){
    const r=await fetch('/api/publicaciones'+url,opciones)
    if(!r.ok){const detalle=(await r.json().catch(()=>({}))).detail;throw Error(typeof detalle==='string'?detalle:'No se pudo completar la operación. Comprueba el servicio local.')}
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
  let vista='archivo', periodo='Semana', inicio='', fin=''
  const medios={estado:'Estados de WhatsApp',canal:'Canal de WhatsApp',mensaje:'Mensajes directos'}
  const iso=d=>[d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
  const hoy=()=>iso(new Date())
  const fecha=f=>f?f.split('-').reverse().join('/'):'—'
  const canales=c=>JSON.parse(c).map(k=>medios[k]).join(', ')||'Sin canal registrado'
  function accion(p,t,fn){
    const b=crear(p,'button',t)
    b.type='button'
    b.onclick=async()=>{
      b.disabled=true
      try{await fn()}catch(e){mensaje.textContent=e.message}finally{b.disabled=false}
    }
    return b
  }
  const enviar=(ruta,datos)=>pedir(ruta,{method:'POST',headers:{'Content-Type':'application/json','X-Veriux':'publicaciones'},body:JSON.stringify(datos)})
  function imagen(p,r){
    const enlace=crear(p,'a'), img=crear(enlace,'img')
    enlace.href='/api/publicaciones/'+r.id+'/imagen';enlace.target='_blank';enlace.rel='noopener'
    img.src=enlace.href+'?miniatura=true';img.width=76;img.alt='Ampliar '+r.nombre;img.loading='lazy'
    return enlace.href
  }
  function campoFecha(p,nombre,valor){
    const lab=crear(p,'label',nombre), input=crear(lab,'input')
    input.type='date';input.value=valor;input.required=true
    return input
  }
  function editarFecha(r,publicar){
    abrir(publicar?'Marcar como publicada':'Programar publicación')
    crear(contenido,'h3',r.nombre)
    const campo=campoFecha(contenido,publicar?'Fecha de publicación':'Fecha programada',publicar?hoy():r.proxima||hoy())
    if(publicar)campo.max=hoy();else campo.min=hoy()
    const checks=[]
    if(publicar)for(const [valor,nombre] of Object.entries(medios)){
      const lab=crear(contenido,'label'), c=crear(lab,'input')
      c.type='checkbox';c.value=valor;lab.append(' '+nombre);checks.push(c)
    }
    const operacion=crypto.randomUUID()
    accion(contenido,'Guardar',async()=>{
      if(!campo.reportValidity())return
      if(publicar){
        const canales=checks.filter(c=>c.checked).map(c=>c.value)
        if(!canales.length){mensaje.textContent='Elige al menos un canal.';return}
        await enviar('/'+r.id+'/emisiones',{fecha:campo.value,canales,operacion})
      }else{
        const url='/'+r.id+'/programar',datos={fecha:campo.value}
        const resp=await enviar(url,datos)
        if(resp.aviso){
          if(!confirm('Un producto de este diseño ya se publicó el '+fecha(resp.aviso)+'. ¿Programarlo de todos modos?'))return
          await enviar(url,{...datos,continuar:true})
        }
      }
      await mostrar()
    })
    accion(contenido,'Volver',mostrar)
  }
  function rango(tipo){
    const d=new Date(), h=new Date(d)
    if(tipo==='Mes'){d.setDate(1);h.setMonth(h.getMonth()+1,0)}
    else{d.setDate(d.getDate()-(d.getDay()+6)%7);h.setTime(d.getTime());h.setDate(d.getDate()+6)}
    inicio=iso(d);fin=iso(h)
  }
  async function mostrarCalendario(turno){
    if(!inicio)rango(periodo)
    const selector=crear(contenido,'select')
    selector.setAttribute('aria-label','Periodo')
    for(const t of ['Semana','Mes','Personalizado'])selector.add(new Option(t,t))
    selector.value=periodo
    selector.onchange=()=>{periodo=selector.value;if(periodo!=='Personalizado')rango(periodo);mostrar()}
    if(periodo==='Personalizado'){
      const desde=campoFecha(contenido,'Desde',inicio),hasta=campoFecha(contenido,'Hasta',fin)
      accion(contenido,'Consultar',()=>{if(!desde.reportValidity()||!hasta.reportValidity())return
        if(desde.value>hasta.value){mensaje.textContent='Revisa el orden de las fechas.';return}
        inicio=desde.value;fin=hasta.value;return mostrar()})
    }else for(const salto of [-1,1])accion(contenido,salto<0?'Anterior':'Siguiente',()=>{
      const d=new Date(inicio+'T12:00:00'),h=new Date(fin+'T12:00:00')
      if(periodo==='Semana'){d.setDate(d.getDate()+salto*7);h.setDate(h.getDate()+salto*7)}
      else{d.setMonth(d.getMonth()+salto);h.setTime(d.getTime());h.setMonth(h.getMonth()+1,0)}
      inicio=iso(d);fin=iso(h);return mostrar()
    })
    const filas=await pedir('/calendario?desde='+inicio+'&hasta='+fin)
    if(turno!==generacion)return
    mensaje.textContent=fecha(inicio)+' – '+fecha(fin)+' · '+filas.length+' registros'
    let dia=''
    for(const r of filas){
      if(dia!==r.fecha){dia=r.fecha;crear(contenido,'h3',fecha(dia))}
      const fila=crear(contenido,'article');imagen(fila,r)
      const info=crear(fila,'div');crear(info,'b',r.nombre)
      crear(info,'p',r.estado+(r.real?' · '+fecha(r.real)+' · '+canales(r.canales):''))
      if(!r.real)accion(info,'Publicada',()=>editarFecha(r,true))
    }
  }
  async function mostrar(){
    abrir('Mis publicaciones')
    const turno=generacion
    const nav=crear(contenido,'nav')
    for(const [k,t] of [['archivo','Diseños'],['calendario','Calendario'],['papelera','Papelera']]){
      const b=accion(nav,t,()=>{vista=k;pagina=0;return mostrar()})
      b.setAttribute('aria-pressed',String(k===vista))
    }
    try{
      if(vista==='calendario'){await mostrarCalendario(turno);return}
      if(estado.paso===2)revision.pintar()
      await Promise.all([...tareas])
      const papelera=vista==='papelera'
      const filas=await pedir('?offset='+pagina+'&papelera='+papelera)
      if(turno!==generacion)return
      if(!filas.length&&pagina){pagina-=25;return mostrar()}
      mensaje.textContent=papelera?'Los diseños se conservan aquí durante 30 días.':filas.length?'':'Todavía no hay publicaciones.'
      if(estado.items.some(i=>versiones.get(i)?.estado==='error'))mensaje.textContent='Hay diseños pendientes de guardar. Comprueba el servicio local.'
      const ids=new Set()
      const verbo=papelera?'Restaurar':'Mover a la papelera'
      async function moverIds(lista){
        if(!lista.length||(!papelera&&!confirm('¿Mover '+lista.length+' publicación(es) a la papelera?')))return
        await enviar('/papelera',{ids:lista,restaurar:papelera});await mostrar()
      }
      const lote=accion(contenido,verbo+' seleccionadas',()=>moverIds([...ids]));lote.disabled=true
      for(const r of filas){
        const fila=crear(contenido,'article'),check=crear(fila,'input')
        check.type='checkbox';check.setAttribute('aria-label','Seleccionar '+r.nombre)
        check.onchange=()=>{if(check.checked)ids.add(r.id);else ids.delete(r.id);lote.disabled=!ids.size}
        const url=imagen(fila,r),info=crear(fila,'div')
        crear(info,'b',r.nombre)
        crear(info,'p','Creada '+new Date(r.creada*1000).toLocaleDateString('es-MX')+' · Publicada '+r.veces+' veces · Última '+fecha(r.ultima)+' · Próxima '+fecha(r.proxima))
        if(!papelera){
          const a=crear(info,'a','Descargar imagen');a.href=url;a.download=r.nombre+'.png'
          accion(info,'Publicada',()=>editarFecha(r,true))
          accion(info,r.proxima||r.veces?'Reprogramar fecha':'Programar fecha',()=>editarFecha(r,false))
          if(r.veces)accion(info,'Historial',async()=>{
            const eventos=await pedir('/'+r.id+'/historial');if(turno!==generacion)return
            abrir('Historial · '+r.nombre)
            for(const e of eventos)crear(contenido,'p',fecha(e.fecha)+' · '+canales(e.canales))
            accion(contenido,'Volver',mostrar)
          })
        }
        accion(info,verbo,()=>moverIds([r.id]))
      }
      if(pagina)accion(contenido,'Anterior',()=>{pagina-=25;return mostrar()})
      if(filas.length===25)accion(contenido,'Siguiente',()=>{pagina+=25;return mostrar()})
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
  const historial=()=>{vista='archivo';pagina=0;mostrar()}
  el('verArchivo').onclick=()=>{cerrarAjustes();historial()}
  el('archivoRevision').onclick=historial
  el('categoriaDia').onclick=sugerir
  el('archivoCerrar').onclick=()=>modal.close()
  if(!local)for(const id of ['verArchivo','archivoRevision','categoriaDia'])el(id).hidden=true
  return {archivar}
})()
