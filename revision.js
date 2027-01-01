// Revisión y entrega. Los PNG y el ZIP se crean en el navegador.
window.revision=(()=>{
  const dlg=el('ventana3'), caja=el('contenido3'), aviso=t=>el('mensaje3').textContent=t
  let ampliada=null, ocupado=false, reloj, vence
  const nombre=i=>i.name||i.origName
  function abrir(titulo,html){
    clearInterval(reloj)
    el('cab3').textContent=titulo
    caja.innerHTML=html
    aviso('')
    if(!dlg.open)dlg.showModal()
    dlg.scrollTop=0
  }
  el('cerrar3').onclick=()=>dlg.close()
  dlg.addEventListener('cancel',e=>{if(ocupado)e.preventDefault()})
  dlg.addEventListener('close',()=>{ampliada=null;clearInterval(reloj)})
  function lienzo(i,w){
    const c=document.createElement('canvas')
    c.width=w;c.height=w*16/9
    c.valido=dibujarReyes(c.getContext('2d'),i,c.width,c.height,logo)
    return c
  }
  function pintar(){
    const a=estado.items, g=el('rev_galeria')
    el('titulo3').textContent=a.length===1?'Revisa tu publicación':'Revisa tus '+a.length+' publicaciones'
    g.replaceChildren()
    for(const i of a){
      const b=document.createElement('button'), c=lienzo(i,270), t=document.createElement('span')
      b.className='pub'+(c.valido?'':' invalida')
      if(c.valido)window.historial?.archivar(i,lienzo)
      b.dataset.id=i.id
      t.textContent=(c.valido?'':'Revisar · ')+nombre(i)
      b.title=nombre(i)+' · '+i.key
      b.append(c,t);b.onclick=()=>ampliar(i);g.append(b)
    }
    if(!a.length)g.textContent='Selecciona productos para preparar tus publicaciones.'
    el('exportar').disabled=el('movil3').disabled=!a.length
  }
  function mover(delta){
    const a=estado.items
    if(ampliada&&a.length)ampliar(a[(indiceDe(ampliada)+delta+a.length)%a.length])
  }
  dlg.addEventListener('keydown',e=>{
    if(!ampliada||e.target.matches('input,select,textarea'))return
    if(['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();mover(e.key==='ArrowLeft'?-1:1)}
  })
  function ampliar(i){
    ampliada=i
    abrir(nombre(i)+' · '+(indiceDe(i)+1)+' de '+estado.items.length,
      '<div class="fila3"><button class="sec" id="ant3" aria-label="Anterior">←</button>'+
      '<button class="sec" id="editar3">Editar</button><select aria-label="Cambiar diseño" class="plantilla">'+
      '<option value="A">Diseño A</option><option value="B">Diseño B</option><option value="C">Diseño C</option></select>'+
      '<button class="sec" id="sig3" aria-label="Siguiente">→</button></div>'+
      '<details><summary>Más opciones</summary><div id="variantes3"></div>'+
      '<button class="op3 sec" id="png3">Descargar esta publicación</button></details>')
    const c=lienzo(i,540)
    c.className='gran3';caja.prepend(c)
    if(!c.valido){
      const falta=faltantes(i).filter(t=>t!=='confirmación comercial')
      aviso(i.plantilla==='gama'&&(i.coloresDisponibles||'').split('\n').length>5?'El texto tiene más de 5 líneas. Une o quita un renglón para descargar.':falta.length?'Falta '+falta.join(', ')+'. Pulsa Editar.':'Revisa el largo del texto y los colores de las variantes.')
    }
    el('ant3').onclick=()=>mover(-1)
    el('sig3').onclick=()=>mover(1)
    el('editar3').onclick=()=>{dlg.close();seleccionar(i)}
    const sel=caja.querySelector('select')
    const opciones=[['colores','Colores y precios'],['producto','Producto destacado'],['detalle','Materiales'],['gama','Producto y colores disponibles']]
    for(const [valor,nombre] of opciones)sel.add(new Option(nombre,valor))
    function campoDiseno(nombre,prop,valor,ejemplo){
      const multilinea=prop==='coloresDisponibles'
      const etiqueta=document.createElement('label'), campo=document.createElement(multilinea?'textarea':'input')
      if(multilinea){campo.rows=5;campo.style.width='100%';campo.wrap='off'}
      etiqueta.textContent=nombre
      campo.value=valor;campo.placeholder=ejemplo
      campo.oninput=()=>{
        i[prop]=multilinea?campo.value:campo.value.trim();i.confirmed=false
        const nuevo=lienzo(i,540)
        nuevo.className='gran3';caja.querySelector('canvas').replaceWith(nuevo)
        el('png3').disabled=!nuevo.valido
        aviso(nuevo.valido?'':i.plantilla==='gama'&&(i.coloresDisponibles||'').split('\n').length>5?'El texto tiene más de 5 líneas. Une o quita un renglón para descargar.':'Revisa el nombre, precio, presentación y sticker.')
      }
      campo.onchange=()=>cambioComercial(i)
      etiqueta.append(campo);caja.querySelector('.fila3').after(etiqueta)
    }
    if(i.plantilla==='detalle')campoDiseno('Condición de venta (opcional)','condicionVenta',i.condicionVenta||'','Ej. Mínimo 5 pliegos por color')
    if(i.plantilla==='gama'){
      campoDiseno('Texto personalizado (hasta 5 líneas)','coloresDisponibles',i.coloresDisponibles??coloresDePublicacion(i),'Rojo, azul, amarillo')
      campoDiseno('Sticker (opcional)','sticker',i.sticker||'','Oferta, Promoción…')
    }
    sel.value=i.plantilla
    sel.onchange=()=>{i.plantilla=sel.value;i.plantillaManual=true;cambioComercial(i);ampliar(i)}
    el('png3').disabled=!c.valido
    el('png3').onclick=()=>{
      if(!i.confirmed&&!confirm('¿Verificaste la foto, el precio, la presentación y la existencia?'))return
      i.confirmed=true;render();descargar(i)
    }
    for(const v of i.familia?[]:i.variantes){
      const lab=document.createElement('label'), txt=document.createElement('input'), color=document.createElement('input')
      lab.textContent='Color · '+v.clave
      txt.value=v.color||'';txt.maxLength=40;color.type='color';color.title='Tono'
      color.value=v.hex||tonos[normalizar(v.color).toUpperCase()]||'#ffffff'
      const actualizar=()=>{
        v.color=txt.value.trim();v.hex=color.value;cambioComercial(i)
        const nuevo=lienzo(i,540);nuevo.className='gran3';caja.querySelector('canvas').replaceWith(nuevo)
        el('png3').disabled=!nuevo.valido
        aviso(nuevo.valido?'':'Revisa la presentación y los colores.')
      }
      txt.onchange=color.onchange=actualizar
      lab.append(txt,color);el('variantes3').append(lab)
    }
    if(!i.familia&&i.variantes.length===1){
      const lab=document.createElement('label'), check=document.createElement('input'), group=document.createElement('button')
      check.type='checkbox';check.className='marcar';check.checked=!!i.marcado
      check.onchange=()=>{i.marcado=check.checked}
      lab.append(check,' Marcar para agrupar');group.id='agrupar';group.className='op3 sec'
      group.textContent='Agrupar claves marcadas';group.onclick=()=>{dlg.close();agruparMarcadas()}
      el('variantes3').append(lab,group)
    }
  }

  // ZIP sin recomprimir PNG. El índice guarda nombres ASCII y posiciones en bytes.
  const tabla=Array.from({length:256},(_,x)=>{
    for(let k=0;k<8;k++)x=x&1?0xedb88320^(x>>>1):x>>>1
    return x>>>0
  })
  function registro(...valores){
    const b=[]
    for(const [n,largo] of valores)for(let k=0;k<largo;k++)b.push((n>>>(8*k))&255)
    return new Uint8Array(b)
  }
  async function zip(files){
    const partes=[], indice=[]
    let pos=0, tam=0
    for(const f of files){
      const name=new TextEncoder().encode(f.name)
      let crc=-1
      for(const x of new Uint8Array(await f.arrayBuffer()))crc=tabla[(crc^x)&255]^(crc>>>8)
      const campos=registro([20,2],[0,2],[0,2],[0,2],[33,2],[~crc,4],[f.size,4],[f.size,4],[name.length,2],[0,2])
      partes.push(registro([0x04034b50,4]),campos,name,f)
      indice.push(registro([0x02014b50,4],[20,2]),campos,registro([0,4],[0,2],[0,4],[pos,4]),name)
      pos+=30+name.length+f.size;tam+=46+name.length
    }
    const fin=registro([0x06054b50,4],[0,4],[files.length,2],[files.length,2],[tam,4],[pos,4],[0,2])
    return new Blob([...partes,...indice,fin],{type:'application/zip'})
  }
  async function archivos(){
    const files=[]
    for(const [k,i] of estado.items.entries()){
      const c=lienzo(i,1080)
      if(!c.valido||estadoDe(i)!=='LISTA')throw Error('Revisa '+nombre(i)+' antes de continuar.')
      const png=await new Promise(resolve=>c.toBlob(resolve,'image/png'))
      if(!png)throw Error('No se pudo crear el PNG.')
      files.push(new File([png],'Veriux-'+String(k+1).padStart(2,'0')+'.png',{type:'image/png'}))
      c.width=0
    }
    return files
  }
  function descargarZip(blob){
    const a=document.createElement('a')
    a.href=URL.createObjectURL(blob);a.download='Veriux.zip';a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),60000)
  }
  async function carpeta(dir,files){
    const sub='Veriux-'+new Date().toISOString().replace(/[:.]/g,'-')+'-'+crypto.getRandomValues(new Uint32Array(1))[0]
    const destino=await dir.getDirectoryHandle(sub,{create:true})
    for(const f of files){
      const h=await destino.getFileHandle(f.name,{create:true})
      const out=await h.createWritable()
      try{await out.write(f);await out.close()}catch(e){await out.abort().catch(()=>{});throw e}
    }
    aviso('Se guardaron '+files.length+' PNG en '+dir.name+'/'+sub)
  }
  async function peticion(ruta,body){
    if(location.protocol==='file:')throw Error('Inicia Veriux con el servicio local para usar el enlace.')
    const r=await fetch('/api/entrega'+ruta,{method:'POST',headers:{'X-Veriux':'entrega'},body})
    const j=await r.json()
    if(!r.ok)throw Error(j.error||'No se pudo abrir la entrega.')
    return j
  }
  async function enlace(files,wa){
    const partes=[]
    for(const f of files){
      const n=new DataView(new ArrayBuffer(4))
      n.setUint32(0,f.size);partes.push(n,f)
    }
    const j=await peticion('',new Blob(partes))
    abrir(wa?'Compartir por WhatsApp':'Escanea con tu celular',
      '<p>Usa la misma Wi-Fi y mantén Veriux abierto. Cualquier persona con el enlace en esa red podrá descargar las fotos.</p>'+
      '<img alt="Código QR para abrir las publicaciones"><div id="links3"></div>'+
      '<button id="revocar3" class="op3 sec">Desactivar enlace</button>')
    caja.querySelector('img').src='data:image/png;base64,'+j.qr
    function link(label,url){
      const a=document.createElement('a')
      a.className='op3';a.href=url;a.textContent=label;a.target='_blank';a.rel='noopener noreferrer'
      el('links3').append(a)
    }
    if(wa)link('Abrir WhatsApp con el enlace','https://wa.me/?text='+encodeURIComponent('Publicaciones de Veriux. Abre en la misma Wi-Fi antes de que venza el enlace. '+j.url))
    link('Ver página de descarga',j.url)
    const detener=el('detener3')
    detener.hidden=false
    clearTimeout(vence)
    vence=setTimeout(()=>{detener.hidden=true},j.segundos*1000)
    const fin=Date.now()+j.segundos*1000
    function caducar(){clearInterval(reloj);caja.replaceChildren();aviso('Enlace desactivado. Puedes crear otro.')}
    function cuenta(){
      const n=Math.ceil((fin-Date.now())/1000)
      if(n<=0)return caducar()
      aviso('Vence en '+Math.floor(n/60)+':'+String(n%60).padStart(2,'0')+'. Cerrar esta ventana mantiene activo el enlace.')
    }
    reloj=setInterval(cuenta,1000);cuenta()
    detener.onclick=el('revocar3').onclick=async()=>{
      try{await peticion('/cerrar');detener.hidden=true;if(dlg.open&&el('revocar3'))caducar()}
      catch{clearInterval(reloj);(dlg.open?aviso:msg)('No se pudo confirmar el cierre. Detén el servicio para cortar la transferencia.')}
    }
  }
  function opcion(texto,fn){
    const b=document.createElement('button')
    b.textContent=texto;b.className='op3 sec'
    b.onclick=async()=>{
      if(ocupado)return
      ocupado=true;el('cerrar3').disabled=true;caja.inert=true
      aviso('Preparando publicaciones…')
      try{await fn()}
      catch(e){aviso(e.name==='AbortError'?'Cancelado.':e.message||'No se pudo completar. Prueba con el ZIP.')}
      finally{ocupado=false;el('cerrar3').disabled=false;caja.inert=false}
    }
    caja.append(b)
    return b
  }
  function menu(movil){
    const mal=estado.items.find(i=>!lienzo(i,270).valido)
    if(mal){ampliar(mal);return}
    ampliada=null
    abrir(movil?'Enviar al celular':'Descargar publicaciones','<p>Elige cómo recibir las '+estado.items.length+' imágenes PNG.</p>')
    if(!estado.items.every(i=>estadoDe(i)==='LISTA')){
      const lab=document.createElement('label')
      lab.innerHTML='<input type="checkbox" id="confirmar_todas"> Verifiqué fotos, precios, presentaciones y existencias.'
      caja.append(lab)
      lab.firstChild.onchange=e=>{
        if(e.target.checked)confirmarTodas()
        else{estado.items.forEach(i=>i.confirmed=false);render()}
        for(const b of caja.querySelectorAll('button:not([data-falta])'))b.disabled=!e.target.checked
      }
    }
    if(movil){
      const p=document.createElement('p')
      p.textContent='El QR y los enlaces usan una red Wi-Fi privada de confianza durante 10 minutos. La transferencia local es por HTTP.'
      caja.append(p)
      opcion('Escanear código QR',async()=>enlace(await archivos(),false))
      opcion('Compartir por WhatsApp',async()=>{
        const files=await archivos()
        abrir('Compartir por WhatsApp','<p>Para enviar fuera de tu Wi-Fi, usa los archivos adjuntos. El enlace solo funciona en tu red.</p>')
        if(navigator.share&&navigator.canShare?.({files})){
          opcion('Compartir imágenes · elige WhatsApp',async()=>{
            await navigator.share({files});aviso('Se cerró el menú de compartir.')
          })
        }else{
          caja.firstChild.textContent='Este navegador no comparte archivos directamente. En la misma Wi-Fi puedes enviar un enlace. Para otra red, adjunta el ZIP en WhatsApp.'
          opcion('Descargar ZIP para adjuntar',async()=>{descargarZip(await zip(files));aviso('Adjunta Veriux.zip como documento en WhatsApp.')})
        }
        opcion('Crear enlace para WhatsApp · misma Wi-Fi',()=>enlace(files,true))
        aviso('')
      })
    }else{
      const b=opcion('Guardar en una carpeta',async()=>{
        const dir=await window.showDirectoryPicker({mode:'readwrite'})
        await carpeta(dir,await archivos())
      })
      if(!window.showDirectoryPicker){
        b.disabled=true;b.dataset.falta='1';b.textContent='Carpeta disponible en Chrome o Edge de escritorio'
      }
      opcion('Descargar archivo ZIP',async()=>{
        descargarZip(await zip(await archivos()));aviso('Descarga solicitada. Busca Veriux.zip en Descargas.')
      })
    }
    if(el('confirmar_todas'))for(const b of caja.querySelectorAll('button'))b.disabled=true
  }
  el('exportar').onclick=()=>menu(false)
  el('movil3').onclick=()=>menu(true)
  return {pintar}
})()
