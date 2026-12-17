# MEMORY.md — Kool TPV
Memoria entre sesiones. Actualización: 2026-11-14, rama `windows-beta`. Máximo ~50 líneas.

## Editoriales y fuentes
- UI 50/50 (editorial arriba, fuente abajo); WEB de editorial = botón IR, URL de fuente = OBTENER.
- PLATAFORMA elige el adaptador de `TIPOS_FUENTE`: fuente = config en BD, adaptador = código.
- Mac y Windows tienen fuentes/accesos propios en BD: `git pull` no los copia.

## Shopify
- SUBIDA NUEVO/EDITAR con builders sin widgets. Stock: subida `changeFromQuantity: null`; SINC `on_hand`.
- Masiva: `metafieldsSet` en bloques de 25, nunca `productSet` (borra omitidos); excluye
  rich_text/file_reference; modos AÑADIR/CAMBIAR/QUITAR. Varios metacampos por producto
  (`_mf_lista`, repetir uno lo reemplaza) y franja CAMBIOS PREPARADOS con ✕ por cambio.
  QUITAR en valor único/escalar = `metafieldsDelete` (lee antes; sin valor = omitido); en listas
  sigue escribiendo `[]`; familia no tiene QUITAR. Columna VALOR ACTUAL (solo lectura, hilo con
  token anti-resultados antiguos): `leer_valores_metacampo`; '—' sin valor, '?' no leído;
  `VirtualNavList.refresh()` repinta sin perder selección.
- Colecciones API 2026-07: `collectionUpdate` selectionsToAdd/Remove + `inCollection`.
  Familia masiva: entrar nueva -> metacampo -> salir antigua; AÑADIR solo si no tenía.
- Rebaja ficha (migr. 069): % en centésimas, NULL = sin configurar; `price` = final,
  `compareAtPrice` = base; UPDATE con COALESCE (otros flujos no pisan).
- Espejo cómic en EDICIÓN MASIVA almacén: 4 claves de GRUPOS, ausente = borrar, ajenas conservadas.
- Label estado web: EN LA WEB/NO SUBIDO/CAMBIOS PENDIENTES, solo lectura de BD.
- IA: OpenAIService sirve OpenAI y Gemini (endpoint compatible); chips CONFIG IA por proveedor,
  claves Gemini A-E en `shopify_ia_gemini_api_keys` con rotación y fallback; modelo por defecto
  gemini-3.6-flash; fallos SEO en shopify_sync_log (acción SEO_IA).

## Metaobjetos (`kool_tpv/METAOBJETOS-API.md`)
- METACAMPOS y masiva admiten metaobject_reference único además de listas; secciones en 2 columnas.
- Stock sync genérico por `productos`+`shopify_product_mapping` (lo crea la ficha; NUEVO producción no).
- `ficha_juego` HECHO: crear/actualizar metaobjeto por producto + formulario vivo desde
  fieldDefinitions (`ficha_juego_dialog.py`). OBTENER autorellena jugadores/edad/tiempo en 'juego'.
- `metacampos_grupo` por tipo (migr. 070-071, una sola vez): 'comic'/'juego'/NULL en `tipos`,
  selector en CONFIG->TIPOS. Ficha muestra los 4 campos del grupo; METACAMPOS_PROPIOS cubre las 8.
- `familia` (único, `81dd8ca`): botón FAMILIA en la ficha (todos los tipos); en METACAMPOS_PROPIOS
  -> subir sin familia BORRA la de Shopify. Colecciones de familia automáticas.
- Fuentes juegos: `sdgames_web` (pública por nombre), `devir_web` (login Magento, por EAN).
  Asmodee pendiente (Akamai 403; b2b.asmodee.es o navegador real).

## Reglas y fuentes OBTENER
- Mac = pruebas, Windows = tienda; enlaces Shopify son locales por BD.
- Stock por `StockMovementService.aplicar_movimiento` en transacción; cola durable tras confirmar.
- Vales = pago; OBTENER: géneros a METACAMPOS (no TAGS), nunca PVP.
  LINK multi `url (etiqueta); ...`; avance_comic solo con etiqueta Avance.
- `shopify_publico` (Milky Way): suggest.json trae la ficha; página extra tolerante a 429.
  Pendiente evaluar Azeta como principal de Milky Way (reserva hoy solo si falla).
- Astiberri por EAN (/search XHR aprobado pese a Disallow); sin adaptador propio -> Azeta.
- La Cúpula (`lacupula_web`, `102fe87`): web pública WooCommerce por nombre (ISBN no indexado);
  API store para ficha, HTML para autor (/autores/) y avance calameo. Verifica EAN por el SKU.
- Planeta (`758b158`): sinopsis completa del script `#full-synopsis`, no del div resumen.
  UI EQUIVALENCIAS = nombre oficial -> palabras por comas (ej. `manga shonen` bajo Shonen).
- Fragilidad: Panini Queue-it, Azeta reCAPTCHA, Ivrea AJAX (usa sitemap). Credenciales nunca en logs.

## Almacén / Proveedores (dic-2026)
- ProveedoresUI: toasts en guardar/eliminar, confirmación de borrado (bloqueado si tiene
  productos o albaranes), aviso de duplicados/parecidos (`buscar_similares`), buscador
  SearchableCombo, CONSULTAR ALBARANES abre `show_consultar` filtrado (back_callback
  mantiene el filtro al volver del detalle). Service lee columnas por NOMBRE (`_COLUMNAS`).
- Alta rápida: `services/producto_rapido_service.py` (SKU=EAN o generado, stock 0) la usan
  el importador CSV y `crear_producto_rapido_dialog.py` (EAN desconocido en Entrada Manual).

## Ticket regalo (dic-2026, migr. 072)
- Tabla `tickets_regalo`: codigo EAN-13 prefijo 97, ticket_id, fecha_caducidad
  (desde la VENTA, reimprimir no reinicia), estado activo/canjeado/anulado.
- Validez: `configuracion.ticket_regalo_dias` (30). Botón REGALO en TicketsSubView
  emite/reimprime con modal de días restantes; venta > plazo → no emite.
- `VentaRegaloTicketGenerator` = venta sin precios + {{BARCODE}}; textos
  100% en configuracion (migr. 073-074): header/footer_regalo + ticket_regalo_texto,
  editables en CONFIG->IMPRESION->TEXTOS (tipo 'regalo' con campo extra y preview).
- Cabecera genérica (impresora_service) usa shop_name/fiscal_* si faltan las claves
  ticket_nombre_negocio/direccion/nif, que nunca se escriben (claves muertas).
- Botón REGALO en la barra de navegación de tickets (la de filtros lo dejaba con
  ancho 0 en ventanas estrechas — bug de pack side=right en Tk).
- Escáner '97' (tpv_controller) valida y ata `_ticket_regalo_pendiente` al carrito;
  `confirmar_devolucion` lo marca canjeado (un solo uso); cancelar devolución lo suelta.
- PENDIENTE (idea del usuario, PAUSADA — retomar al volver): producto vendible
  "Ticket Regalo". DECIDIDO: sirve para importe Y para artículo concreto; al
  escanear canjea según tipo (importe -> descuenta como vale; artículo -> se
  entrega a 0€); caducidad con clave propia `regalo_dias`. Diseño propuesto:
  tabla `regalos` nueva (codigo EAN-13 prefijo 96, tipo, importe_cents |
  producto_id, dedicatoria, ticket_id origen, estado), diálogo al añadir el
  producto al carrito, generador propio con textos en configuracion.
  PREGUNTAS SIN RESPONDER: 1) importe con saldo parcial o un solo uso;
  2) artículo exacto o admite cambio de talla; 3) dedicatoria con nombre del
  regalante o texto fijo; 4) días por defecto de `regalo_dias` (propuesto 90).

## Deuda conocida
- crear_producto_ui grande; tests de base no verdes; openai sin usar; docs antiguos. No tocar sin permiso.
