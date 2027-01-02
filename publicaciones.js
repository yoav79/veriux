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
  const seleccion=new Set()
  let desplazamiento=0,confirmacion=''
  const filtros={nombre:'',estado:'',campo:'dia',desde:'',hasta:'',orden:'creada',direccion:'desc',duplicados:false,grupo:'',rotacion:false}
  const normal=s=>String(s||'').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().trim()
  function recordarPosicion(){desplazamiento=modal.scrollTop}
  function editarFecha(r,publicar,ids=[r.id]){
    recordarPosicion()
    abrir(publicar?'Marcar como publicada':'Programar publicación')
    crear(contenido,'h3',ids.length>1?ids.length+' publicaciones':r.nombre)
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
      const mediosElegidos=checks.filter(c=>c.checked).map(c=>c.value)
      if(publicar&&!mediosElegidos.length){mensaje.textContent='Elige al menos un canal.';return}
      if(ids.length>1&&!confirm('¿'+(publicar?'Registrar como publicadas':'Programar')+' '+ids.length+' publicaciones para el '+fecha(campo.value)+'?'))return
      const datos={ids,accion:publicar?'publicar':'programar',fecha:campo.value,canales:mediosElegidos,operacion}
      const resp=await enviar('/lote',datos)
      if(resp.aviso){
        if(!confirm('Una clave se publicó el '+fecha(resp.aviso)+'. ¿Continuar con la programación?'))return
        await enviar('/lote',{...datos,continuar:true})
      }
      confirmacion=ids.length+(publicar?' publicación(es) registrada(s).':' publicación(es) programada(s).')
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
    accion(contenido,'Productos con más tiempo sin promocionarse',async()=>{
      recordarPosicion()
      const t=generacion
      const {fechas}=await pedir('/usadas')
      if(t!==generacion)return
      abrir('Rotación por producto')
      const productosDisponibles=window.erpPorClave?Array.from(window.erpPorClave.values(),r=>[r.clave,r.nombre]):productos
      const ordenados=[...productosDisponibles].sort((a,b)=>(fechas[a[0]]||0)-(fechas[b[0]]||0)||a[1].localeCompare(b[1],'es'))
      accion(contenido,'Volver al calendario',mostrar)
      const lista=crear(contenido,'div')
      let offset=0
      const mas=accion(contenido,'Ver más',dibujar)
      function dibujar(){
        for(const [k,n] of ordenados.slice(offset,offset+50))crear(lista,'p',n+' · '+k+' · '+(fechas[k]?'Última publicación '+new Date(fechas[k]*1000).toLocaleDateString('es-MX'):'Nunca publicado'))
        offset+=50;mas.hidden=offset>=ordenados.length
      }
      dibujar()
    })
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
      const b=accion(nav,t,()=>{vista=k;pagina=0;desplazamiento=0;seleccion.clear();return mostrar()})
      b.setAttribute('aria-pressed',String(k===vista))
    }
    try{
      if(vista==='calendario'){await mostrarCalendario(turno);if(turno===generacion){modal.scrollTop=desplazamiento;if(confirmacion){mensaje.textContent=confirmacion+' '+mensaje.textContent;confirmacion=''}}return}
      if(estado.paso===2)revision.pintar()
      await Promise.all([...tareas])
      const papelera=vista==='papelera'
      const todos=await pedir('/indice?papelera='+papelera)
      if(turno!==generacion)return
      const grupos=new Map()
      for(const r of todos){
        r.grupo=normal(r.nombre)+'|'+r.firma
        grupos.set(r.grupo,(grupos.get(r.grupo)||0)+1)
      }
      const controles=crear(contenido,'section')
      controles.className='filtrosArchivo'
      function campo(t,nombre,valor){
        const lab=crear(controles,'label',nombre),input=crear(lab,t)
        input.value=valor;return input
      }
      function opciones(nombre,prop,pares){
        const e=campo('select',nombre,'')
        for(const [v,t] of pares)e.add(new Option(t,v))
        e.value=filtros[prop]
        e.onchange=()=>{filtros[prop]=e.value;reiniciar()}
      }
      function reiniciar(){pagina=0;seleccion.clear();desplazamiento=0;pintarLista()}
      const buscar=campo('input','Buscar producto',filtros.nombre)
      buscar.type='search';buscar.oninput=()=>{filtros.nombre=buscar.value;reiniciar()}
      opciones('Estado','estado',[['','Todos'],['pendiente','Pendiente'],['publicada','Publicada'],['nunca','Nunca utilizada']])
      opciones('Filtrar fecha','campo',[['dia','Creación'],['proxima','Programada'],['ultima','Última publicación']])
      for(const [k,t] of [['desde','Desde'],['hasta','Hasta']]){
        const e=campo('input',t,'');e.type='date';e.value=filtros[k]
        e.onchange=()=>{filtros[k]=e.value;reiniciar()}
      }
      opciones('Ordenar por','orden',[['creada','Creación'],['nombre','Nombre'],['proxima','Fecha programada'],['ultima','Última publicación'],['rotacion','Última promoción del producto']])
      opciones('Dirección','direccion',[['asc','Ascendente'],['desc','Descendente']])
      for(const [prop,t] of [['duplicados','Posibles duplicados'],['rotacion','Sin promoción en 30 días']]){
        const e=campo('input',t,'');e.type='checkbox';e.checked=filtros[prop]
        e.onchange=()=>{filtros[prop]=e.checked;filtros.grupo='';reiniciar()}
      }
      const panel=crear(contenido,'div')
      const verbo=papelera?'Restaurar':'Mover a la papelera'
      async function moverIds(lista){
        if(!lista.length||!confirm('¿'+verbo+' '+lista.length+' publicación(es)?'))return
        recordarPosicion()
        await enviar('/papelera',{ids:lista,restaurar:papelera})
        lista.forEach(id=>seleccion.delete(id));confirmacion='Cambio guardado en '+lista.length+' publicación(es).';await mostrar()
      }
      function pintarLista(){
        panel.replaceChildren()
        const corte=new Date();corte.setDate(corte.getDate()-30)
        const limite=iso(corte)
        const resultados=todos.filter(r=>{
          const f=r[filtros.campo]
          return normal(r.nombre).includes(normal(filtros.nombre))&&
            (!filtros.desde||f&&f>=filtros.desde)&&(!filtros.hasta||f&&f<=filtros.hasta)&&
            (!filtros.estado||(filtros.estado==='nunca'?!r.veces:filtros.estado==='publicada'?r.veces:!!r.proxima||!r.veces))&&
            (!filtros.duplicados||grupos.get(r.grupo)>1)&&(!filtros.grupo||r.grupo===filtros.grupo)&&
            (!filtros.rotacion||!r.rotacion||r.rotacion<=limite)
        })
        const key=filtros.orden
        resultados.sort((a,b)=>{
          const cmp=key==='creada'?a.creada-b.creada:String(a[key]||'').localeCompare(String(b[key]||''),'es')
          return (filtros.direccion==='asc'?cmp:-cmp)||a.id.localeCompare(b.id)
        })
        pagina=Math.max(0,Math.min(pagina,Math.floor(Math.max(0,resultados.length-1)/25)*25))
        const filas=resultados.slice(pagina,pagina+25)
        const cantidadDup=todos.filter(r=>grupos.get(r.grupo)>1).length
        mensaje.textContent=[confirmacion,resultados.length+' resultados',cantidadDup?cantidadDup+' posibles duplicados':'',papelera?'Recuperables durante 30 días':''].filter(Boolean).join(' · ')
        if(filtros.grupo)accion(panel,'Salir del grupo de duplicados',()=>{filtros.grupo='';reiniciar()})
        const barra=crear(panel,'div');barra.className='accionesArchivo'
        const contador=crear(barra,'strong'),acciones=[], casillas=[]
        function actualizarSeleccion(){
          contador.textContent=seleccion.size+' seleccionadas'
          acciones.forEach(b=>b.disabled=!seleccion.size)
          casillas.forEach(([e,id])=>{e.checked=seleccion.has(id)})
        }
        for(const [t,registros] of [['Seleccionar visibles',filas],['Seleccionar todos los resultados',resultados]]){
          accion(barra,t,()=>{registros.forEach(r=>seleccion.add(r.id));actualizarSeleccion()})
        }
        accion(barra,'Deseleccionar todas',()=>{seleccion.clear();actualizarSeleccion()})
        acciones.push(accion(barra,verbo,()=>moverIds([...seleccion])))
        if(!papelera)for(const [t,publicar] of [['Programar / reprogramar',false],['Marcar publicadas',true]]){
          acciones.push(accion(barra,t,()=>editarFecha(resultados.find(r=>seleccion.has(r.id)),publicar,[...seleccion])))
        }
      for(const r of filas){
        const fila=crear(panel,'article'),check=crear(fila,'input')
        check.type='checkbox';check.setAttribute('aria-label','Seleccionar '+r.nombre)
        casillas.push([check,r.id]);check.onchange=()=>{if(check.checked)seleccion.add(r.id);else seleccion.delete(r.id);actualizarSeleccion()}
        const url=imagen(fila,r),info=crear(fila,'div')
        crear(info,'b',r.nombre)
        crear(info,'p','Creada '+new Date(r.creada*1000).toLocaleDateString('es-MX')+' · Publicada '+r.veces+' veces · Última '+fecha(r.ultima)+' · Próxima '+fecha(r.proxima))
        if(grupos.get(r.grupo)>1)accion(info,'Revisar '+grupos.get(r.grupo)+' posibles duplicados',()=>{filtros.grupo=r.grupo;reiniciar()})
        if(!papelera){
          const a=crear(info,'a','Descargar imagen');a.href=url;a.download=r.nombre+'.png'
          accion(info,'Publicada',()=>editarFecha(r,true))
          accion(info,r.proxima||r.veces?'Reprogramar fecha':'Programar fecha',()=>editarFecha(r,false))
          if(r.veces)accion(info,'Historial',async()=>{
            recordarPosicion();const eventos=await pedir('/'+r.id+'/historial');if(turno!==generacion)return
            abrir('Historial · '+r.nombre)
            for(const e of eventos)crear(contenido,'p',fecha(e.fecha)+' · '+canales(e.canales))
            accion(contenido,'Volver',mostrar)
          })
        }
        accion(info,verbo,()=>moverIds([r.id]))
      }
        actualizarSeleccion()
        if(pagina)accion(panel,'Anterior',()=>{pagina-=25;pintarLista();modal.scrollTop=0})
        if(pagina+25<resultados.length)accion(panel,'Siguiente',()=>{pagina+=25;pintarLista();modal.scrollTop=0})
      }
      const presentes=new Set(todos.map(r=>r.id))
      for(const id of seleccion)if(!presentes.has(id))seleccion.delete(id)
      pintarLista();modal.scrollTop=desplazamiento;confirmacion=''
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
  const historial=()=>{vista='archivo';pagina=0;desplazamiento=0;seleccion.clear();mostrar()}
  el('verArchivo').onclick=()=>{cerrarAjustes();historial()}
  el('archivoRevision').onclick=historial
  el('categoriaDia').onclick=sugerir
  el('archivoCerrar').onclick=()=>modal.close()
  if(!local)for(const id of ['verArchivo','archivoRevision','categoriaDia'])el(id).hidden=true
  return {archivar}
})()
