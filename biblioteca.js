/* ------------------------------------------------------------------
   Biblioteca permanente de fotografías (U02C).

   Fuente prioritaria de fotografías. Guarda en el equipo (SQLite +
   archivos) y funciona sin internet una vez guardadas. Solo requiere
   el servicio local (iniciar.sh / iniciar.bat).
------------------------------------------------------------------- */
(function(){
  'use strict'
  const V=window.ventana
  const conServicio=location.protocol==='http:'||location.protocol==='https:'
  const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))

  async function pedir(ruta,opciones){
    const respuesta=await fetch(ruta,opciones)
    let cuerpo={}
    try{cuerpo=await respuesta.json()}catch(e){cuerpo={}}
    if(!respuesta.ok)throw new Error(cuerpo.error||('Error '+respuesta.status))
    return cuerpo
  }
  function estado(txt,clase){
    const e=document.getElementById('bib_estado')
    e.textContent=txt||''
    e.className='nota'+(clase?' '+clase:'')
  }

  /* ---------------------- indicadores ----------------------
     Se cuentan sobre el catálogo cargado en la bandeja (la lista
     seleccionable), no sobre toda la empresa. */
  async function indicadores(){
    if(!conServicio)return
    const claves=productos.map(p=>p[0])
    try{
      const d=await pedir('/api/biblioteca/indicadores?claves='+encodeURIComponent(claves.join(',')))
      document.getElementById('bib_total').textContent=d.total_catalogo
      document.getElementById('bib_aprob').textContent=d.aprobadas
      document.getElementById('bib_sin').textContent=d.sin_foto
      document.getElementById('bib_cobertura').textContent=d.cobertura+'%'
      document.getElementById('bib_pie').textContent=
        'Los indicadores cuentan el catálogo cargado en esta sesión, no el catálogo completo de la empresa.'
    }catch(e){/* sin datos no bloquea la bandeja */}
  }

  /* ---------------------- bandeja: foto principal ---------------------- */
  window.biblioteca={}
  window.biblioteca.recuperarPrincipal=async function(item){
    if(!conServicio||!item||item.familia)return
    const previa=item.photo, turno=item.tok
    try{
      const d=await pedir('/api/biblioteca/principales?claves='+encodeURIComponent(item.key))
      const f=(d.principales||{})[item.key]
      if(!f||previa!==item.photo||turno!==item.tok)return
      // No sobrescribir una foto elegida a mano sin confirmación.
      if(item.photo&&!confirm('La biblioteca tiene una fotografía aprobada para '+item.key+'. ¿Reemplazar la foto actual?'))return
      const respuesta=await fetch('/api/biblioteca/imagen/'+f.foto_id+'/proc')
      if(!respuesta.ok)return
      const blob=await respuesta.blob()
      const archivo=new File([blob],f.nombre_archivo||'biblioteca',{type:blob.type||'image/jpeg'})
      const p=await V.cargarFoto(archivo)
      if(previa!==item.photo||turno!==item.tok)return
      if(item.photo)V.liberarFoto(item)
      item.photo=p
      item.confirmed=false
      const info=await pedir('/api/biblioteca/revision?clave='+encodeURIComponent(item.key)+
        '&descripcion='+encodeURIComponent(item.origName))
      V.render()
      estado('Fotografía de la biblioteca aplicada a '+item.key+
        (info.cambio?' · La descripción cambió: la asociación quedó marcada para revisión.':''),'')
    }catch(e){/* sin servicio o sin foto: la bandeja sigue normal */}
  }

  /* ---------------------- guardar foto actual ---------------------- */
  async function guardarActual(){
    const d=V.actual()
    if(d?.familia)return estado("Las fotografías de familia se revisan en Fotografías.","error")
    if(!d){estado('Elige un producto primero.','error');return}
    if(!d.photo){estado('La publicación no tiene fotografía cargada.','error');return}
    estado('Guardando en la biblioteca…')
    try{
      // La foto vive en un canvas/img: se re-codifica a PNG para guardarla.
      const src=d.photo.src
      let blob
      if(src instanceof HTMLCanvasElement){
        blob=await new Promise(res=>src.toBlob(res,'image/png'))
      }else{
        const cv=document.createElement('canvas')
        cv.width=d.photo.w
        cv.height=d.photo.h
        cv.getContext('2d').drawImage(src,0,0)
        blob=await new Promise(res=>cv.toBlob(res,'image/png'))
      }
      const respuesta=await fetch('/api/biblioteca/guardar',{
        method:'POST',body:blob,
        headers:{
          'x-veriux-clave':d.key,
          'x-veriux-descripcion':d.origName,
          'x-veriux-nombre':d.photo.name||'fotografia',
          'x-veriux-procedencia':'bandeja'
        }})
      const cuerpo=await respuesta.json()
      if(!respuesta.ok)throw new Error(cuerpo.error||'Error '+respuesta.status)
      estado('Fotografía guardada en la biblioteca para '+d.key+
        '. Apruébala desde la lista para que se use automáticamente.')
      buscar()
    }catch(err){estado('No se pudo guardar: '+err.message,'error')}
  }

  /* ---------------------- resultados ---------------------- */
  let resultados=[]
  function pintar(){
    const caja=document.getElementById('bib_resultados')
    caja.innerHTML=''
    if(!resultados.length){
      caja.innerHTML='<p class="vacio">La biblioteca no tiene fotografías para esa búsqueda.</p>'
      return
    }
    const rejilla=document.createElement('div')
    rejilla.className='rs-rejilla'
    resultados.forEach(f=>{
      const d=document.createElement('div')
      d.className='resultado'
      d.innerHTML=
        '<img class="rs-mini" loading="lazy" alt="Miniatura de la biblioteca">'+
        '<div class="rs-detalle">'+
        '<span class="rs-fuente"></span>'+
        '<span class="rs-res"></span>'+
        '<span class="rs-lic"></span>'+
        '</div>'+
        '<div class="rs-acciones">'+
        '<button type="button" class="bib-ampliar">Ampliar</button>'+
        '<button type="button" class="bib-aprobar">Aprobar</button>'+
        '<button type="button" class="bib-principal">Principal</button>'+
        '<button type="button" class="bib-usar">Usar en la publicación</button>'+
        '<button type="button" class="bib-desasociar peligro">Desasociar</button>'+
        '</div>'
      d.querySelector('.rs-fuente').textContent=(f.principal?'★ Principal · ':'')+
        (f.aprobada?'Aprobada':'Pendiente')+(f.revisar?' · Revisar (descripción cambió)':'')
      d.querySelector('.rs-res').textContent=f.clave+' · '+f.ancho+' × '+f.alto+' px · '+
        (f.bytes>1048576?(f.bytes/1048576).toFixed(1)+' MB':Math.round(f.bytes/1024)+' KB')
      d.querySelector('.rs-lic').textContent=f.procedencia+(f.licencia?' · '+f.licencia:'')
      const miniatura=d.querySelector('.rs-mini')
      miniatura.src='/api/biblioteca/imagen/'+f.foto_id+'/mini'
      miniatura.onerror=()=>{miniatura.replaceWith(Object.assign(document.createElement('span'),{className:'rs-sin',textContent:'Vista no disponible'}))}
      d.querySelector('.bib-ampliar').onclick=()=>window.open('/api/biblioteca/imagen/'+f.foto_id+'/orig','_blank','noopener')
      d.querySelector('.bib-aprobar').onclick=async()=>{
        try{
          await pedir('/api/biblioteca/aprobar',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({foto_id:f.foto_id,clave:f.clave})})
          estado('Fotografía aprobada para '+f.clave+'.');buscar()
        }catch(err){estado(err.message,'error')}
      }
      d.querySelector('.bib-principal').onclick=async()=>{
        try{
          await pedir('/api/biblioteca/principal',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({foto_id:f.foto_id,clave:f.clave})})
          estado('Fotografía principal actualizada para '+f.clave+'.');buscar()
        }catch(err){estado(err.message,'error')}
      }
      d.querySelector('.bib-desasociar').onclick=async()=>{
        if(!confirm('¿Desasociar esta fotografía del producto '+f.clave+'? La imagen se conserva en la biblioteca.'))return
        try{
          await pedir('/api/biblioteca/desasociar',{method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({foto_id:f.foto_id,clave:f.clave})})
          estado('Fotografía desasociada de '+f.clave+'.');buscar()
        }catch(err){estado(err.message,'error')}
      }
      d.querySelector('.bib-usar').onclick=async()=>{
        const item=V.actual()
        if(item?.familia)return estado("Usa Ver otras en Fotografías para cambiar la imagen de familia.","error")
        if(!item){estado('Elige un producto primero.','error');return}
        if(item.key!==f.clave&&!confirm('La fotografía pertenece a '+f.clave+' y la publicación es '+item.key+'. ¿Asociarla también a '+item.key+'?'))return
        try{
          const respuesta=await fetch('/api/biblioteca/imagen/'+f.foto_id+'/proc')
          if(!respuesta.ok)throw new Error('No se pudo leer la fotografía')
          const blob=await respuesta.blob()
          const archivo=new File([blob],f.nombre_archivo||'biblioteca',{type:blob.type||'image/jpeg'})
          const p=await V.cargarFoto(archivo)
          if(item.photo)V.liberarFoto(item)
          item.photo=p
      item.confirmed=false
          item.confirmed=false
          const ok=document.getElementById('ok');if(ok)ok.checked=false
          V.render()
          estado('Fotografía de la biblioteca aplicada a '+item.key+'. Confirma los datos comerciales.')
        }catch(err){estado(err.message,'error')}
      }
      rejilla.appendChild(d)
    })
    caja.appendChild(rejilla)
  }
  async function buscar(){
    if(!conServicio)return
    estado('Buscando en la biblioteca…')
    try{
      const p=new URLSearchParams({
        clave:document.getElementById('bib_clave').value,
        descripcion:document.getElementById('bib_descripcion').value,
        filtro:document.getElementById('bib_filtro').value})
      const d=await pedir('/api/biblioteca/buscar?'+p)
      resultados=d.resultados||[]
      pintar()
      estado(resultados.length?('Biblioteca: '+resultados.length+' fotografía(s).'):'Sin coincidencias en la biblioteca.')
    }catch(err){estado('No se pudo consultar la biblioteca: '+err.message,'error')}
  }

  /* ---------------------- arranque ---------------------- */
  function sinServicio(){
    document.getElementById('bib_nota').textContent=
      'La biblioteca necesita el servicio local: ejecuta iniciar.sh (Windows: iniciar.bat). Las fotografías guardadas se recuperan sin internet.'
    ;['bib_buscar','bib_guardar_actual'].forEach(id=>{
      const b=document.getElementById(id);if(b){b.disabled=true;b.title='Requiere el servicio local'}})
  }
  document.getElementById('bib_buscar').onclick=buscar
  document.getElementById('bib_guardar_actual').onclick=guardarActual
  if(!conServicio)sinServicio()
  else indicadores()
  window.biblioteca.buscar=buscar
  window.biblioteca.indicadores=indicadores
})()
