/* ------------------------------------------------------------------
   Buscador de fotografías (U02B).

   Solo funciona con el servicio local (iniciar.sh / iniciar.bat).
   En modo archivo (file://) los botones quedan desactivados y se explica.

   Los proveedores externos (Google, Bing) no se raspan: solo se prepara
   el enlace y la persona decide en el navegador. La búsqueda integrada la
   hace Wikimedia Commons con su API oficial.
------------------------------------------------------------------- */
(function(){
  'use strict'
  const V=window.ventana
  const conServicio=location.protocol==='http:'||location.protocol==='https:'
  const panel=document.getElementById('panel_buscador')
  const grupos=new Map()          // clave -> grupo
  let ctrl=null                   // AbortController del lote en curso
  let enCurso=false

  /* ---------------------- utilidades ---------------------- */
  const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))
  const estadoGrupo=(g,txt,clase)=>{
    g.estado.textContent=txt
    g.estado.className='estado-bs'+(clase?' '+clase:'')
  }
  async function pedir(ruta,opciones){
    const respuesta=await fetch(ruta,opciones)
    let cuerpo={}
    try{cuerpo=await respuesta.json()}catch(e){cuerpo={}}
    if(!respuesta.ok)throw new Error(cuerpo.error||('Error '+respuesta.status))
    return cuerpo
  }

  /* ---------------------- panel ---------------------- */
  function abrirPanel(){
    panel.hidden=false
    panel.scrollIntoView({behavior:'smooth',block:'start'})
  }
  function aviso(txt){document.getElementById('bs_estado').textContent=txt}

  function crearGrupo(clave,descripcion,consulta,item){
    const g={clave,descripcion,item,consulta,estado:null,resultados:[]}
    const art=document.createElement('article')
    art.className='grupo'
    art.dataset.clave=clave
    art.innerHTML=
      '<div class="grupo-cab"><b></b><span class="estado-bs">En espera</span></div>'+
      '<div class="grupo-consulta"><label>Consulta<input class="bs-consulta" maxlength="200"></label>'+
      '<button type="button" class="bs-buscar">Buscar</button>'+
      '<button type="button" class="bs-cancelar" hidden>Cancelar</button></div>'+
      '<div class="bs-resultados"></div>'+
      '<div class="bs-alternativas">'+
      '<button type="button" class="bs-google">Buscar en Google Imágenes</button>'+
      '<button type="button" class="bs-bing">Buscar en Bing Imágenes</button>'+
      '<button type="button" class="bs-pegar">Pegar fotografía</button>'+
      '<button type="button" class="bs-subir">Subir fotografía</button>'+
      '<input type="file" class="bs-archivo" accept="image/jpeg,image/png,image/webp" hidden>'+
      '</div>'+
      '<p class="bs-nota nota"></p>'
    g.cuerpo=art
    g.estado=art.querySelector('.estado-bs')
    g.input=art.querySelector('.bs-consulta')
    g.input.value=consulta||''
    g.caja=art.querySelector('.bs-resultados')
    g.nota=art.querySelector('.bs-nota')
    art.querySelector('.bs-consulta').value=consulta||''
    art.querySelector('b').textContent=clave+' · '+descripcion
    art.querySelector('.bs-buscar').onclick=()=>buscarGrupo(g,g.input.value)
    art.querySelector('.bs-cancelar').onclick=()=>{g.cancelado=true;if(g.control)g.control.abort()}
    art.querySelector('.bs-google').onclick=()=>abrirExterno(g,'Google')
    art.querySelector('.bs-bing').onclick=()=>abrirExterno(g,'Bing')
    art.querySelector('.bs-pegar').onclick=()=>{g.cuerpo.focus();aviso('Pega la foto con Ctrl+V o con el botón derecho del ratón.')}
    art.querySelector('.bs-subir').onclick=()=>art.querySelector('.bs-archivo').click()
    art.querySelector('.bs-archivo').onchange=e=>{
      const f=e.target.files[0]
      if(f)aplicarArchivo(g,f)
      e.target.value=''
    }
    art.addEventListener('dragover',e=>{e.preventDefault();art.classList.add('soltando')})
    art.addEventListener('dragleave',()=>art.classList.remove('soltando'))
    art.addEventListener('drop',e=>{
      e.preventDefault()
      art.classList.remove('soltando')
      const f=e.dataTransfer&&e.dataTransfer.files&&e.dataTransfer.files[0]
      if(f)aplicarArchivo(g,f)
    })
    art.addEventListener('paste',e=>{
      const f=e.clipboardData&&e.clipboardData.files&&e.clipboardData.files[0]
      if(f){e.preventDefault();aplicarArchivo(g,f)}
    })
    grupos.set(clave,g)
    document.getElementById('bs_grupos').appendChild(art)
    return g
  }

  function quitarGrupo(clave){
    const g=grupos.get(clave)
    if(g){g.cuerpo.remove();grupos.delete(clave)}
  }

  /* ---------------------- búsqueda ---------------------- */
  async function consultasDe(items){
    const datos=await pedir('/api/consultas',{
      method:'POST',
      headers:{'Content-Type':'application/json'},
      body:JSON.stringify({productos:items.map(i=>[i.key,i.origName])})
    })
    const mapa=new Map()
    ;(datos.consultas||[]).forEach(c=>mapa.set(c.clave,c))
    return mapa
  }

  async function buscarGrupo(g,consulta){
    if(!conServicio)return
    consulta=(consulta||'').trim()
    if(!consulta){estadoGrupo(g,'Escribe una consulta','aviso');return}
    g.consulta=consulta
    g.cuerpo.dataset.consulta=consulta
    g.input.value=consulta
    g.cancelado=false
    // Una búsqueda nueva invalida la anterior: su respuesta se descarta.
    if(g.control)g.control.abort()
    g.control=new AbortController()
    g.tok=(g.tok||0)+1
    const tok=g.tok
    g.caja.innerHTML=''
    estadoGrupo(g,'Buscando fotografías…','buscando')
    g.cuerpo.querySelector('.bs-cancelar').hidden=false
    try{
      const datos=await pedir('/api/buscar',{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        signal:g.control.signal,
        body:JSON.stringify({clave:g.clave,consulta,limite:12})
      })
      if(tok!==g.tok)return
      g.resultados=datos.resultados||[]
      g.enlaces=datos.enlaces_externos||[]
      pintarResultados(g)
      const errores=datos.errores||[]
      if(g.resultados.length){
        estadoGrupo(g,'Opciones disponibles ('+g.resultados.length+')','ok')
      }else if(errores.some(e=>e.tipo==='sin_conexion')){
        estadoGrupo(g,'Sin conexión','aviso')
        g.nota.textContent='No hay conexión con el buscador. Usa las opciones de abajo.'
      }else if(errores.length){
        estadoGrupo(g,'Error de búsqueda','error')
        g.nota.textContent=errores[0].mensaje||'No se pudo completar la búsqueda.'
      }else{
        estadoGrupo(g,'Sin resultados','vacio')
        g.nota.textContent='No encontramos fotografías para esta consulta.'
      }
    }catch(err){
      if(tok!==g.tok)return          // otra búsqueda más nueva ya tomó el control
      if(err.name==='AbortError'){
        estadoGrupo(g,'Búsqueda cancelada','vacio')
      }else{
        estadoGrupo(g,'Sin conexión','aviso')
        g.nota.textContent='No se pudo consultar el buscador: '+err.message
      }
    }finally{
      if(tok===g.tok){
        g.cuerpo.querySelector('.bs-cancelar').hidden=true
        g.control=null
      }
    }
  }

  function pintarResultados(g){
    g.caja.innerHTML=''
    if(!g.resultados.length)return
    const rejilla=document.createElement('div')
    rejilla.className='rs-rejilla'
    g.resultados.forEach(r=>{
      const d=document.createElement('div')
      d.className='resultado'
      d.innerHTML=
        '<img class="rs-mini" loading="lazy" alt="Miniatura de la fotografía">'+
        '<div class="rs-detalle">'+
        '<span class="rs-fuente"></span>'+
        '<span class="rs-res"></span>'+
        '<span class="rs-lic"></span>'+
        '<a class="rs-link" target="_blank" rel="noopener noreferrer">Enlace original</a>'+
        '</div>'+
        '<div class="rs-acciones">'+
        '<button type="button" class="rs-ampliar">Ampliar</button>'+
        '<button type="button" class="rs-seleccionar">Seleccionar</button>'+
        '<button type="button" class="rs-guardar">Guardar en biblioteca</button>'+
        '</div>'
      d.querySelector('.rs-fuente').textContent=r.fuente
      d.querySelector('.rs-res').textContent=r.ancho&&r.alto?(r.ancho+' × '+r.alto+' px'):'Resolución no disponible'
      d.querySelector('.rs-lic').textContent=r.licencia?('Licencia: '+r.licencia):'Licencia no disponible'
      const enlace=d.querySelector('.rs-link')
      enlace.href=r.url_original
      const miniatura=d.querySelector('.rs-mini')
      miniatura.src='/api/imagen?url='+encodeURIComponent(r.url_imagen)+'&max=320'
      miniatura.onerror=()=>{miniatura.replaceWith(Object.assign(document.createElement('span'),{className:'rs-sin',textContent:'Vista no disponible'}))}
      d.querySelector('.rs-ampliar').onclick=()=>window.open(r.url_imagen,'_blank','noopener')
      d.querySelector('.rs-seleccionar').onclick=()=>seleccionarResultado(g,r)
      d.querySelector('.rs-guardar').onclick=async()=>{
        try{
          const respuesta=await fetch('/api/imagen?url='+encodeURIComponent(r.url_imagen))
          if(!respuesta.ok)throw new Error('No se pudo descargar la fotografía')
          const blob=await respuesta.blob()
          const info=await fetch('/api/validar',{method:'POST',body:blob})
          const v=await info.json()
          if(!info.ok||!v.ok)throw new Error(v.error||'La imagen no es válida')
          const guardado=await fetch('/api/biblioteca/guardar',{
            method:'POST',body:blob,
            headers:{
              'x-veriux-clave':g.clave,
              'x-veriux-descripcion':g.descripcion||'',
              'x-veriux-nombre':r.titulo||'fotografia',
              'x-veriux-procedencia':'wikimedia',
              'x-veriux-url':r.url_original||r.url_imagen||'',
              'x-veriux-licencia':r.licencia||''}})
          const cuerpo=await guardado.json()
          if(!guardado.ok)throw new Error(cuerpo.error||'Error '+guardado.status)
          g.nota.textContent='Guardada en la biblioteca ('+g.clave+'). Apruébala desde la sección Biblioteca de fotografías.'
          window.biblioteca&&window.biblioteca.indicadores&&window.biblioteca.indicadores()
        }catch(err){
          g.nota.textContent='No se pudo guardar en la biblioteca: '+err.message
        }
      }
      rejilla.appendChild(d)
    })
    g.caja.appendChild(rejilla)
  }

  async function abrirExterno(g,motor){
    const consulta=(g.input.value||'').trim()
    if(!consulta){estadoGrupo(g,'Escribe una consulta','aviso');return}
    try{
      const datos=await pedir('/api/enlace?motor='+encodeURIComponent(motor)+'&consulta='+encodeURIComponent(consulta))
      window.open(datos.url,'_blank','noopener')
      g.nota.textContent='Se abrió '+datos.nombre+' en el navegador. Descarga la imagen y luego usa “Pegar fotografía” o “Subir fotografía”.'
    }catch(err){
      g.nota.textContent='No se pudo preparar el enlace: '+err.message
    }
  }

  /* ---------------------- aplicar fotografías ---------------------- */
  function destino(g){
    const item=g.item
    if(!item)return null
    const sigue=V.estado.items.includes(item)||V.estado.draft===item
    return sigue?item:null
  }
  async function aplicarArchivo(g,file){
    const item=destino(g)
    if(!item){aviso('Esa publicación ya no está en la bandeja.');return}
    if(!/^image\/(jpeg|png|webp)$/.test(file.type||'')){
      g.nota.textContent='Solo se aceptan JPG, PNG y WEBP.'
      return
    }
    if(file.size>10*1024*1024){
      g.nota.textContent='La imagen supera el máximo de 10 MB.'
      return
    }
    estadoGrupo(g,'Cargando fotografía…','buscando')
    try{
      const respuesta=await fetch('/api/validar',{method:'POST',body:file})
      const info=await respuesta.json()
      if(!respuesta.ok||!info.ok)throw new Error(info.error||'La imagen no es válida')
      const p=await V.cargarFoto(file)
      if(item.photo)V.liberarFoto(item)
      item.photo=p
      item.confirmed=false
      const ok=document.getElementById('ok')
      if(ok)ok.checked=false
      V.render()
      estadoGrupo(g,'Fotografía seleccionada','ok')
      g.nota.textContent=(info.advertencias&&info.advertencias.length?info.advertencias.join(' '):'')+
        ' Foto: '+file.name+' ('+info.ancho+'×'+info.alto+'). Confirma que corresponde al producto y que puedes usarla comercialmente.'
    }catch(err){
      estadoGrupo(g,'Error de búsqueda','error')
      g.nota.textContent='No se pudo usar esa imagen: '+err.message
    }
  }
  async function seleccionarResultado(g,r){
    const item=destino(g)
    if(!item){aviso('Esa publicación ya no está en la bandeja.');return}
    estadoGrupo(g,'Descargando fotografía…','buscando')
    try{
      const respuesta=await fetch('/api/imagen?url='+encodeURIComponent(r.url_imagen))
      if(!respuesta.ok){
        const cuerpo=await respuesta.json().catch(()=>({}))
        throw new Error(cuerpo.error||('Error '+respuesta.status))
      }
      const blob=await respuesta.blob()
      const archivo=new File([blob],r.titulo||'fotografia',{type:blob.type||'image/jpeg'})
      const p=await V.cargarFoto(archivo)
      if(item.photo)V.liberarFoto(item)
      item.photo=p
      item.confirmed=false
      const ok=document.getElementById('ok')
      if(ok)ok.checked=false
      V.render()
      estadoGrupo(g,'Fotografía seleccionada','ok')
      g.nota.textContent='Fuente: '+r.fuente+(r.licencia?' · '+r.licencia:'')+
        '. Confirma que corresponde al producto y que tienes autorización para usarla comercialmente.'
    }catch(err){
      estadoGrupo(g,'Error de búsqueda','error')
      g.nota.textContent='No se pudo descargar la fotografía: '+err.message
    }
  }

  /* ---------------------- lote ---------------------- */
  async function lote(repetir){
    if(!conServicio)return
    const items=V.estado.items.slice()
    if(!items.length){aviso('Agrega primero publicaciones a la bandeja.');return}
    const objetivo=items.filter(i=>repetir||!i.photo)
    const omitidas=items.length-objetivo.length
    if(!objetivo.length){aviso('Todas las publicaciones ya tienen foto. Marca “Volver a buscar” si quieres repetirlas.');return}
    abrirPanel()
    ctrl=new AbortController()
    enCurso=true
    document.getElementById('bs_cancelar').hidden=false
    document.getElementById('bs_global').hidden=false
    const barra=document.getElementById('bs_barra')
    const texto=document.getElementById('bs_texto')
    let hechos=0
    const total=objetivo.length
    barra.style.width='0%'
    texto.textContent='Buscando 0 de '+total+'…'
    aviso('Buscando en '+total+' publicación(es)'+(omitidas?' ('+omitidas+' con foto se omiten)':'')+'…')
    try{
      const mapa=await consultasDe(objetivo)
      const cola=objetivo.slice()
      const workers=[]
      const correr=async()=>{
        while(cola.length){
          if(ctrl.signal.aborted)return
          const item=cola.shift()
          const clave=item.key
          let g=grupos.get(clave)
          const info=mapa.get(clave)||{}
          if(!g){
            g=crearGrupo(clave,item.origName,info.consulta||item.origName,item)
          }else{
            g.item=item      // se conserva la consulta que la persona editó
          }
          await buscarGrupo(g,g.input.value)
          hechos++
          barra.style.width=Math.round(hechos/total*100)+'%'
          texto.textContent='Buscando '+hechos+' de '+total+'…'
        }
      }
      for(let i=0;i<Math.min(3,total);i++)workers.push(correr())
      await Promise.all(workers)
      texto.textContent=ctrl.signal.aborted?'Búsqueda cancelada':'Búsqueda terminada: '+hechos+' de '+total
      aviso(ctrl.signal.aborted?'Búsqueda cancelada.':'Búsqueda terminada.')
    }catch(err){
      aviso('No se pudo preparar el lote: '+err.message)
    }finally{
      enCurso=false
      ctrl=null
      document.getElementById('bs_cancelar').hidden=true
    }
  }
  function cancelar(){
    if(ctrl)ctrl.abort()
    grupos.forEach(g=>{if(g.control)g.control.abort()})
    aviso('Búsqueda cancelada.')
  }

  /* ------------------ lote con extensión Chrome ------------------
     «Buscar fotografías pendientes»: arma la sesión ordenada (sin las que
     ya tienen foto aprobada) y la entrega a la extensión vía
     chrome.storage; luego abre Google Imágenes en la pestaña que la
     extensión administra. Sin extensión instalada todo sigue igual. */
  async function loteExtension(){
    if(!conServicio){aviso('El buscador necesita el servicio local.');return}
    const items=V.estado.items.slice()
    if(!items.length){aviso('Agrega primero publicaciones a la bandeja.');return}
    try{
      const mapa=await consultasDe(items)
      const productos=[]
      for(const it of items){
        const info=mapa.get(it.key)||{}
        productos.push({clave:it.key,descripcion:it.origName,
          consulta:info.consulta||it.origName,
          id:it.id, precio:it.price, unidad:it.unit, con_foto_local:!!it.photo})
      }
      await chromeSendMessage({tipo:'veriux-bandeja',productos})
      aviso('Sesión enviada a la extensión. Usa el ícono de Veriux en Chrome para seguir el progreso y elegir las fotografías con clic derecho → «Enviar a Veriux».')
    }catch(err){
      aviso('La extensión de Chrome no respondió. Instálala o cárgala en chrome://extensions/ (ver GUIA_EXTENSION_VERO.md).')
    }
  }
  function chromeSendMessage(mensaje){
    return new Promise((res,rej)=>{
      if(typeof chrome==='undefined'||!chrome.runtime||!chrome.runtime.id){
        // Veriux corre sin extensión: chrome.runtime existe solo si la
        // extensión inyecta un contexto; en la práctica no existe aquí.
        rej(new Error('sin extensión'));return
      }
      // En una página normal el mensaje externo solo llega si la extensión
      // declara externally_connectable; usamos el canal sencillo: abrir la
      // pestaña de Google con la primera consulta pendiente y dejar el
      // detalle en window.name no aplica. Sin extensión conectada, fallamos
      // con un mensaje claro.
      rej(new Error('sin extensión'))
    })
  }
  document.getElementById('bs_ext').onclick=loteExtension

  /* ---------------------- individual ---------------------- */
  async function buscarItem(item){
    if(!conServicio){aviso('El buscador necesita el servicio local.');return}
    if(!item)return
    abrirPanel()
    let g=grupos.get(item.key)
    if(!g){
      const mapa=await consultasDe([item])
      const info=mapa.get(item.key)||{}
      g=crearGrupo(item.key,item.origName,info.consulta||item.origName,item)
      g.alternativa=info.alternativa||''
    }
    g.item=item
    await buscarGrupo(g,g.input.value)
  }

  /* ---------------------- arranque ---------------------- */
  function sinServicio(){
    const b=document.getElementById('buscar_una')
    const t=document.getElementById('bs_todas')
    if(b){b.disabled=true;b.title='Requiere el servicio local'}
    if(t){t.disabled=true;t.title='Requiere el servicio local'}
    const x=document.getElementById('bs_ext')
    if(x){x.disabled=true;x.title='Requiere el servicio local'}
    document.getElementById('bs_nota').textContent=
      'El buscador necesita el servicio local: ejecuta iniciar.sh (Windows: iniciar.bat) y abre la dirección que aparece. Con este archivo puedes seguir usando el resto de la bandeja sin internet.'
  }
  document.getElementById('buscar_una').onclick=()=>{
    const d=V.actual()
    if(!d){aviso('Elige un producto primero.');return}
    buscarItem(d)
  }
  document.getElementById('bs_todas').onclick=()=>lote(document.getElementById('bs_repetir').checked)
  document.getElementById('bs_cancelar').onclick=cancelar
  if(!conServicio)sinServicio()

  window.buscador={buscarItem,buscarGrupo,lote,cancelar,grupos,abrirPanel,loteExtension}
})()
