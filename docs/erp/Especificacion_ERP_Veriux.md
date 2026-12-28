# Exportación de productos desde el ERP para Veriux

**Versión del formato:** 1.0  
**Propósito:** permitir que Veriux actualice el catálogo de publicación cada día sin perder fotografías ni historial.

## Solicitud al proveedor del ERP

Configurar una exportación de Excel (.xlsx) o CSV UTF-8 con una fila por producto vendible o variante. La hoja de Excel debe llamarse **Productos**. Debe incluir los cinco campos obligatorios que aparecen abajo. No incluir costos, proveedores, datos de clientes ni información financiera ajena al precio de venta.

Veriux identificará cada registro por **Clave**. La clave debe ser estable entre exportaciones.

## Campos

| Encabezado exacto | Requisito | Tipo y formato | Ejemplo | Uso |
|---|---|---|---|---|
| Clave | Obligatorio | Texto, única por producto vendible | EJ 001 | Identificador estable. Conservar letras, ceros iniciales y espacios internos. |
| Descripcion | Obligatorio | Texto | Marcatextos ejemplo amarillo | Búsqueda y nombre del producto. |
| ExistenciaDisponible | Obligatorio | Entero igual o mayor que cero | 24 | Cantidad realmente disponible para venta. |
| PrecioVenta | Obligatorio como columna | Decimal MXN, sin signo $ | 16.20 | Precio que Vero desea mostrar. Puede quedar vacío si aún no está autorizado. |
| Categoria | Obligatorio | Texto | Marcadores | Filtro para elegir qué categorías publicar. |
| Activo | Recomendado | Sí o No | Sí | Excluir productos descontinuados aunque tengan existencia. |
| Familia | Recomendado | Texto compartido entre variantes | Marcatextos Ejemplo | Agrupar colores o variantes en una publicación. |
| Variante | Recomendado | Texto | Amarillo | Color, tamaño u otra diferencia visible. |
| UnidadVenta | Recomendado | Texto | Por pieza | Presentación que aparecerá en la publicación. |

**Una fila representa una clave vendible.** Cada color que se elige separadamente debe tener su propia Clave. Sus variantes comparten Familia.

**PrecioVenta** debe ser el importe que Vero autoriza para anunciar. Veriux no calculará un precio a partir del costo.

## Reglas de importación

- Se puede exportar todo el catálogo, incluso productos agotados. Veriux los marcará como no disponibles.
- Un producto será sugerible automáticamente si tiene existencia mayor que cero y precio de venta mayor que cero. Si se exporta Activo, además debe decir Sí. Si el ERP no ofrece ese campo, Veriux se basará en existencia y precio.
- Si tiene existencia pero no precio, aparecerá en búsqueda manual como **Falta precio**. No se sugerirá automáticamente hasta que Vero capture o el ERP exporte un precio.
- Las claves vacías o repetidas se reportarán como errores. Veriux no mezclará dos productos con la misma clave.
- Precios vacíos se permiten. Precios negativos y texto en campos numéricos se reportarán para corregir.
- Familia, Variante y UnidadVenta pueden quedar vacíos. Sin familia, el producto se trata como individual.
- Importar actualiza descripción, existencia, categoría, precio y familia por clave. No borra fotos, aprobaciones, rechazos ni historial asociados a esa clave.
- Una clave que desaparece de una exportación queda en el historial, pero deja de ser candidata automática. No se elimina por ausencia.
- Mantener el mismo nombre de categoría entre exportaciones.

## Formato de archivo

Para Excel:
- Hoja Productos.
- Encabezados en la primera fila.
- Una fila por producto vendible.
- Sin celdas combinadas ni filas de totales.
- Se aceptan columnas adicionales del ERP, que Veriux ignorará.
- No agregar columnas de costo.

Para CSV:
- UTF-8, encabezados en la primera fila, coma como separador y punto decimal.
- Citar campos que contengan comas según el formato CSV estándar.

## Ejemplo ficticio

| Clave | Descripcion | ExistenciaDisponible | PrecioVenta | Categoria | Activo | Familia | Variante | UnidadVenta |
|---|---|---:|---:|---|---|---|---|---|
| EJ 001 | Marcatextos ejemplo amarillo | 24 | 16.20 | Marcadores | Sí | Marcatextos Ejemplo | Amarillo | Por pieza |
| EJ 002 | Marcatextos ejemplo naranja | 18 | 16.20 | Marcadores | Sí | Marcatextos Ejemplo | Naranja | Por pieza |
| EJ 003 | Cuaderno ejemplo profesional | 0 | 42.00 | Cuadernos | Sí |  |  | Por pieza |
| EJ 004 | Producto sin precio autorizado | 12 |  | Papelería | Sí |  |  | Por pieza |

Los nombres y claves de la tabla son ejemplos, no pertenecen al catálogo real.

## Datos que Veriux mantiene fuera del ERP

Veriux mantiene por su cuenta las fotografías, asociaciones por producto, fotos descartadas, plantillas, publicaciones preparadas y fechas de publicación. Solo la confirmación de Vero **Ya publiqué estas publicaciones** actualiza el historial. Descargar un PNG no se registra como publicación.

## Almacenamiento propuesto

La aplicación local conserva su base y biblioteca activa en la computadora de Vero, bajo %LOCALAPPDATA%/Veriux. Se propone una carpeta publicaciones, ordenada por año y mes, y respaldos a la carpeta que Vero elija.

El archivo de publicaciones por fecha y el historial permanente son parte del diseño propuesto, no funciones que deban considerarse disponibles ya. Los respaldos sincronizados con OneDrive o Google Drive deben ser copias cerradas de la base y las imágenes.

## Criterio de aceptación de la exportación

1. Incluye las claves vendibles y las cinco columnas obligatorias.
2. Clave no cambia entre días y no se repite.
3. ExistenciaDisponible representa la cantidad vendible, descontando apartados.
4. PrecioVenta coincide con el precio que Vero autoriza o queda vacío.
5. Cada variante elegible por separado tiene su propia clave y fila.
6. Familia, variante y presentación son consistentes cuando el ERP puede exportarlas.
