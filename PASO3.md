# Paso 3 · Revisar y enviar

En Ubuntu, desde el proyecto instalado, ejecuta una vez
`.venv/bin/python -m pip install -r requirements.txt` y reinicia con
`bash iniciar.sh`. Si el puerto 8765 está ocupado usa
`VERIUX_PUERTO=8766 bash iniciar.sh`. En Windows usa
`.venv\Scripts\python.exe -m pip install -r requirements.txt` e `iniciar.bat`.
La configuración de Brave no cambia.

1. Abre una tarjeta para ampliarla. Cambia el diseño, usa las flechas o pulsa Editar.
   Los cambios de datos se aplican al escribir. En Más opciones puedes ajustar colores,
   marcar claves para agrupar o descargar una imagen.
2. Pulsa Descargar todas o Enviar al celular. Verifica fotos, precios,
   presentaciones y existencias antes de confirmar. Una tarjeta con datos
   faltantes se abre para corregirla antes de descargar.
3. El ZIP contiene los PNG numerados en orden. En navegadores con selector de
   directorio puedes elegir una carpeta. Veriux crea una subcarpeta por tanda.
   Si no aparece el selector o se deniega el acceso, usa ZIP.

## Celular y WhatsApp

El QR abre una página con imágenes individuales y ZIP. Usa una red privada
de confianza, con ambos dispositivos en la misma Wi-Fi y la computadora
despierta. El enlace dura diez minutos desde que se crea. Cerrar el diálogo
lo mantiene activo. Desactívalo al terminar. Una nueva entrega invalida la
anterior. Si modificas la tanda genera un enlace nuevo.

La API sigue en 127.0.0.1. Solo cuando solicitas un enlace se abre otro
puerto TCP temporal en la dirección privada de la computadora. Solo sirve
esta tanda en memoria mediante HTTP sin cifrar. Quien tenga la URL y acceso
a la red puede descargarla. No compartas el enlace públicamente. No se
exponen la biblioteca, el catálogo ni las claves. Si hay una VPN o varias
interfaces puedes especificar la IP privada de la Wi-Fi con VERIUX_IP_LOCAL
antes de iniciar. El aislamiento de clientes o un cortafuegos pueden bloquear
el acceso. En ese caso usa el ZIP sin desactivar las protecciones de red.

Para WhatsApp selecciona la aplicación en el menú del sistema cuando permita
compartir los PNG. También puedes abrir WhatsApp con un mensaje que contiene
el enlace local temporal. Elige el destinatario y confirma el envío ahí.
Si el destinatario está fuera de la red y el navegador no comparte archivos,
descarga el ZIP y adjúntalo como documento.

## Pruebas

Ejecuta QA_UI01.py, QA_BRAVE.py y QA_ENTREGA.py con Playwright y Chromium.
QA_ENTREGA usa una interfaz de prueba local, simula el directorio y el menú
de compartir y no envía mensajes. Si se instala zxing-cpp también decodifica el QR.
