import logging
from pathlib import Path

from .db_wrapper import Database
from kool_tpv.paths import get_resource_path, MIGRACIONES_DIR


def _read_migrations_sql() -> str:
	sql_path = MIGRACIONES_DIR / "base.sql"
	if not sql_path.exists():
		raise FileNotFoundError(f"Migration file not found: {sql_path}")
	return sql_path.read_text(encoding="utf-8")


def initialize_database(db_path: str) -> None:
	"""Initialize database from migrations if needed.

	If db_path == ':memory:' this will execute the migrations in the
	in-memory database.
	"""
	try:
		db = Database(db_path)
		db.connect()
	except Exception as e:
		logging.exception('No se pudo conectar a la DB en initialize_database')
		raise

	try:
		# Run migrations script if critical tables missing
		required_tables = ["productos", "tickets", "cierres"]

		# Migración 042: campo orden en tipos_variantes
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('tipos_variantes')") or [])]
			if 'orden' not in cols:
				logging.info('Aplicando migración 042: campo orden en tipos_variantes')
				db.connection.execute("ALTER TABLE tipos_variantes ADD COLUMN orden INTEGER DEFAULT 0")
				db.connection.commit()
				logging.info('Migración 042 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 042')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 043: campo orden en produccion_colores
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('produccion_colores')") or [])]
			if 'orden' not in cols:
				logging.info('Aplicando migración 043: campo orden en produccion_colores')
				db.connection.execute("ALTER TABLE produccion_colores ADD COLUMN orden INTEGER DEFAULT 0")
				db.connection.commit()
				logging.info('Migración 043 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 043')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 044: campos editorial, nombre_original y sinopsis en productos
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('productos')") or [])]
			nuevos_campos = {
				'editorial': "ALTER TABLE productos ADD COLUMN editorial TEXT",
				'nombre_original': "ALTER TABLE productos ADD COLUMN nombre_original TEXT",
				'sinopsis': "ALTER TABLE productos ADD COLUMN sinopsis TEXT"
			}
			aplicada = False
			for campo, sql in nuevos_campos.items():
				if campo not in cols:
					logging.info(f'Aplicando migración 044: campo {campo} en productos')
					db.connection.execute(sql)
					aplicada = True
			
			if aplicada:
				db.connection.commit()
				logging.info('Migración 044 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 044')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 045: campo datos_tecnicos en productos
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('productos')") or [])]
			if 'datos_tecnicos' not in cols:
				logging.info('Aplicando migración 045: campo datos_tecnicos en productos')
				db.connection.execute("ALTER TABLE productos ADD COLUMN datos_tecnicos TEXT")
				db.connection.commit()
				logging.info('Migración 045 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 045')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 046: eliminar fuente Jikan (API pública en desmantelamiento)
		try:
			db.connection.execute("DELETE FROM configuracion WHERE clave = 'shopify_source_jikan'")
			db.connection.execute("DELETE FROM shopify_source_type_mapping WHERE source_id = 'source_jikan'")
			db.connection.commit()
			logging.info('Migración 046 (retirada de Jikan) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 046')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 047: activar por defecto las fuentes Wikipedia ES/EN
		try:
			db.connection.execute("INSERT OR IGNORE INTO configuracion (clave, valor) VALUES ('shopify_source_wikipedia_es', '1')")
			db.connection.execute("INSERT OR IGNORE INTO configuracion (clave, valor) VALUES ('shopify_source_wikipedia_en', '1')")
			db.connection.commit()
			logging.info('Migración 047 (fuentes Wikipedia activadas) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 047')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 048: mapear Wikipedia ES/EN al tipo MANGA (16) para BUSCAR DATA
		try:
			for src_id in ('source_wikipedia_es', 'source_wikipedia_en'):
				db.connection.execute(
					"INSERT INTO shopify_source_type_mapping (source_id, tipo_id) "
					"SELECT ?, 16 WHERE NOT EXISTS ("
					"SELECT 1 FROM shopify_source_type_mapping WHERE source_id = ? AND tipo_id = 16)",
					(src_id, src_id))
			db.connection.commit()
			logging.info('Migración 048 (Wikipedia mapeada a MANGA) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 048')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 049: tabla de mapeo diseño -> productos Shopify (SUBIDA)
		try:
			db.connection.execute('''
				CREATE TABLE IF NOT EXISTS shopify_diseno_mapping (
					id INTEGER PRIMARY KEY AUTOINCREMENT,
					diseno_codigo TEXT NOT NULL,
					genero TEXT NOT NULL,
					shopify_product_id TEXT NOT NULL,
					handle TEXT,
					last_synced_at DATETIME DEFAULT CURRENT_TIMESTAMP,
					UNIQUE(diseno_codigo, genero)
				)
			''')
			db.connection.commit()
			logging.info('Migración 049 (shopify_diseno_mapping) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 049')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 050: tabla de prompts IA de Shopify (las semillas se gestionan en la 058)
		try:
			db.connection.execute('''
				CREATE TABLE IF NOT EXISTS shopify_prompts (
					id INTEGER PRIMARY KEY AUTOINCREMENT,
					clave TEXT UNIQUE NOT NULL,
					nombre TEXT,
					tipo TEXT,
					texto TEXT,
					texto_default TEXT,
					updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
				)
			''')
			db.connection.commit()
			logging.info('Migración 050 (shopify_prompts) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 050')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 053: sync_web en tipos_variantes
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('tipos_variantes')") or [])]
			if 'sync_web' not in cols:
				logging.info('Aplicando migración 053: sync_web en tipos_variantes')
				db.connection.execute('ALTER TABLE tipos_variantes ADD COLUMN sync_web INTEGER DEFAULT 0')
				# Activar por defecto para Hombre, Mujer e Infantil (IDs 1, 2, 3) para no romper el flujo de camisetas
				db.connection.execute('UPDATE tipos_variantes SET sync_web = 1 WHERE id IN (1, 2, 3)')
				db.connection.commit()
				logging.info('Migración 053 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 053')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 054: categoria_id en tipos (relación con categorías)
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('tipos')") or [])]
			if 'categoria_id' not in cols:
				logging.info('Aplicando migración 054: categoria_id en tipos')
				db.connection.execute('ALTER TABLE tipos ADD COLUMN categoria_id INTEGER REFERENCES categorias(id)')
				db.connection.commit()
				logging.info('Migración 054 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 054')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 055: Shopify — tipos activos para web y precio web por variante
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('tipos')") or [])]
			if 'web_activo' not in cols:
				logging.info('Aplicando migración 055: web_activo en tipos')
				db.connection.execute('ALTER TABLE tipos ADD COLUMN web_activo INTEGER DEFAULT 0')
				db.connection.commit()
				logging.info('Migración 055 (web_activo) aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 055 - web_activo')
			try:
				db.connection.rollback()
			except Exception:
				pass

		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('tipos_variantes')") or [])]
			if 'precio_web' not in cols:
				logging.info('Aplicando migración 055: precio_web en tipos_variantes')
				db.connection.execute('ALTER TABLE tipos_variantes ADD COLUMN precio_web INTEGER DEFAULT 0')
				db.connection.commit()
				logging.info('Migración 055 (precio_web) aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 055 - precio_web')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 056: Shopify — prompts por tipo (clave + tipo únicos)
		try:
			ddl_row = db.fetch_one("SELECT sql FROM sqlite_master WHERE type='table' AND name='shopify_prompts'")
			current_sql = (ddl_row[0] or '') if ddl_row else ''
			needs_recreate = 'UNIQUE(clave, tipo)' not in current_sql and 'UNIQUE (clave, tipo)' not in current_sql
			if needs_recreate:
				logging.info('Aplicando migración 056: shopify_prompts único por clave+tipo')
				db.connection.execute('''
					CREATE TABLE IF NOT EXISTS shopify_prompts_new (
						id INTEGER PRIMARY KEY AUTOINCREMENT,
						clave TEXT NOT NULL,
						nombre TEXT,
						tipo TEXT,
						texto TEXT,
						texto_default TEXT,
						updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
						UNIQUE(clave, tipo)
					)
				''')
				db.connection.execute('''
					INSERT OR IGNORE INTO shopify_prompts_new (id, clave, nombre, tipo, texto, texto_default, updated_at)
					SELECT id, clave, nombre, tipo, texto, texto_default, updated_at FROM shopify_prompts
				''')
				db.connection.execute('DROP TABLE shopify_prompts')
				db.connection.execute('ALTER TABLE shopify_prompts_new RENAME TO shopify_prompts')
				db.connection.commit()
				logging.info('Migración 056 aplicada correctamente')
			else:
				logging.info('Migración 056 ya existente o no necesaria')
		except Exception:
			logging.exception('Error aplicando migración 056')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 057: template_suffix por tipo (Shopify)
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('tipos')") or [])]
			if 'template_suffix' not in cols:
				logging.info('Aplicando migración 057: template_suffix en tipos')
				db.connection.execute('ALTER TABLE tipos ADD COLUMN template_suffix TEXT')
				db.connection.commit()
				logging.info('Migración 057 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 057')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 058: reinicio limpio de shopify_prompts con claves genéricas
		# - Borra todas las filas (claves antiguas camiseta_*, tipos inconsistentes)
		# - Siembra 5 prompts genéricos (tipo NULL) + manga_seo
		# - Los textos de camiseta existentes se conservan como excepción del tipo Camiseta
		try:
			tabla = db.fetch_one("SELECT name FROM sqlite_master WHERE type='table' AND name='shopify_prompts'")
			if tabla:
				# Limpieza permanente de filas con las claves antiguas (en cada arranque)
				db.connection.execute(
					"DELETE FROM shopify_prompts WHERE clave LIKE 'camiseta_%' OR (clave='manga_seo' AND tipo='manga')")
				db.connection.commit()

				ya = db.fetch_one("SELECT id FROM shopify_prompts WHERE clave='tags' AND tipo IS NULL")
				if not ya:
					from kool_tpv.modulos.shopify.services import producto_prompts as _pp

					# Rescatar textos existentes antes de borrar (preferir filas tipo='1')
					old = {}
					for r in (db.fetch_all("SELECT clave, tipo, texto FROM shopify_prompts") or []):
						c, t, tx = r[0], r[1], r[2]
						if tx and (c not in old or t == '1'):
							old[c] = tx

					db.connection.execute("DELETE FROM shopify_prompts")

					def _ins(clave, nombre, tipo, texto, default):
						db.connection.execute(
							"INSERT INTO shopify_prompts (clave, nombre, tipo, texto, texto_default) VALUES (?,?,?,?,?)",
							(clave, nombre, tipo, texto, default))

					# Genéricos (tipo NULL)
					_ins('tags', 'Tags', None, _pp.PROMPT_TAGS, _pp.PROMPT_TAGS)
					_ins('body', 'Body HTML', None, _pp.PROMPT_BODY_HTML, _pp.PROMPT_BODY_HTML)
					_ins('seo', 'SEO Description', None, _pp.PROMPT_SEO_DESCRIPCION, _pp.PROMPT_SEO_DESCRIPCION)
					_ins('seo_title', 'SEO Title', None, _pp.PLANTILLA_SEO_TITLE, _pp.PLANTILLA_SEO_TITLE)
					_ins('html', 'Plantilla HTML', None, _pp.PLANTILLA_HTML, _pp.PLANTILLA_HTML)
					_ins('manga_seo', 'SEO Manga', None,
					     old.get('manga_seo') or _pp.PROMPT_MANGA_SEO, _pp.PROMPT_MANGA_SEO)

					# Excepciones de Camiseta con los textos que ya existían
					cam = db.fetch_one("SELECT id FROM tipos WHERE UPPER(nombre) = 'CAMISETA'")
					if cam:
						cid = str(cam[0])
						_ins('tags', 'Tags', cid,
						     old.get('camiseta_tags') or _pp.PROMPT_TAGS_CAMISETA, _pp.PROMPT_TAGS)
						_ins('body', 'Body HTML', cid,
						     old.get('camiseta_body') or _pp.PROMPT_BODY_HTML_CAMISETA, _pp.PROMPT_BODY_HTML)
						_ins('seo', 'SEO Description', cid,
						     old.get('camiseta_seo') or _pp.PROMPT_SEO_DESCRIPCION_CAMISETA, _pp.PROMPT_SEO_DESCRIPCION)
						_ins('seo_title', 'SEO Title', cid,
						     old.get('camiseta_seo_title') or '{titulo} | {genero} | {marca}', _pp.PLANTILLA_SEO_TITLE)
						_ins('html', 'Plantilla HTML', cid,
						     old.get('camiseta_html') or _pp.PLANTILLA_HTML_CAMISETA, _pp.PLANTILLA_HTML)

					db.connection.commit()
					logging.info('Migración 058 (prompts genéricos) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 058')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 059: Tablas de Tonos y Beneficios para IA
		try:
			rows = db.fetch_all("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('shopify_tonos', 'shopify_beneficios')")
			if not rows or len(rows) < 2:
				logging.info('Aplicando migración 059: Tablas shopify_tonos y shopify_beneficios')
				db.connection.execute("CREATE TABLE IF NOT EXISTS shopify_tonos (id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL UNIQUE)")
				db.connection.execute("CREATE TABLE IF NOT EXISTS shopify_beneficios (id INTEGER PRIMARY KEY AUTOINCREMENT, texto TEXT NOT NULL UNIQUE)")
				
				# Semillas por defecto
				c_tonos = db.fetch_one("SELECT COUNT(*) FROM shopify_tonos")[0]
				if c_tonos == 0:
					tonos = ["Apasionado", "Divertido", "Épico", "Nostálgico 80s", "Profesional", "Sarcástico"]
					for t in tonos:
						db.connection.execute("INSERT OR IGNORE INTO shopify_tonos (nombre) VALUES (?)", (t,))
				
				c_ben = db.fetch_one("SELECT COUNT(*) FROM shopify_beneficios")[0]
				if c_ben == 0:
					beneficios = [
						"Diseño original dibujado a mano por el equipo de Kool Things.",
						"Impresión DTG Epson F2100 de alta definición sobre algodón 100%.",
						"Filosofía Residuo Cero: fabricamos bajo demanda en nuestro taller de Cambrils.",
						"Calidad premium garantizada: algodón peinado de alto gramaje.",
						"Pieza única de Fan Art que no encontrarás en ninguna otra tienda."
					]
					for b in beneficios:
						db.connection.execute("INSERT OR IGNORE INTO shopify_beneficios (texto) VALUES (?)", (b,))
				
				db.connection.commit()
				logging.info('Migración 059 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 059')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 060: shopify_use_variant_as_type en tipos
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('tipos')") or [])]
			if 'shopify_use_variant_as_type' not in cols:
				logging.info('Aplicando migración 060: shopify_use_variant_as_type en tipos')
				db.connection.execute('ALTER TABLE tipos ADD COLUMN shopify_use_variant_as_type INTEGER DEFAULT 0')
				db.connection.commit()
				logging.info('Migración 060 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 060')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 061: shopify_agrupar_variantes en tipos
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('tipos')") or [])]
			if 'shopify_agrupar_variantes' not in cols:
				logging.info('Aplicando migración 061: shopify_agrupar_variantes en tipos')
				db.connection.execute('ALTER TABLE tipos ADD COLUMN shopify_agrupar_variantes INTEGER DEFAULT 0')
				db.connection.commit()
				logging.info('Migración 061 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 061')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 062: tablas editoriales_fuentes + editoriales (datos de
		# manga/cómics). Sustituye al JSON en `configuracion`: traspasa
		# fuentes_editoriales y las credenciales fuente_*, y borra esas claves.
		# Si la tabla quedó creada como 'fuentes', se renombra.
		try:
			tablas = {r[0] for r in (db.fetch_all("SELECT name FROM sqlite_master WHERE type='table'") or [])}
			if 'fuentes' in tablas and 'editoriales_fuentes' not in tablas:
				db.connection.execute("ALTER TABLE fuentes RENAME TO editoriales_fuentes")
				db.connection.commit()
				tablas.discard('fuentes')
				tablas.add('editoriales_fuentes')
				logging.info('Migración 062: fuentes renombrada a editoriales_fuentes')
			if 'editoriales_fuentes' not in tablas or 'editoriales' not in tablas:
				logging.info('Aplicando migración 062: tablas editoriales_fuentes y editoriales')
				db.connection.execute('''CREATE TABLE IF NOT EXISTS editoriales_fuentes (
					id INTEGER PRIMARY KEY AUTOINCREMENT,
					nombre TEXT NOT NULL,
					plataforma TEXT NOT NULL,
					url TEXT,
					nif TEXT,
					usuario TEXT,
					password TEXT)''')
				db.connection.execute('''CREATE TABLE IF NOT EXISTS editoriales (
					id INTEGER PRIMARY KEY AUTOINCREMENT,
					nombre TEXT NOT NULL UNIQUE,
					fuente_id INTEGER REFERENCES editoriales_fuentes(id) ON DELETE SET NULL,
					web_buscar TEXT,
					web_dominio TEXT)''')

				row = db.fetch_one("SELECT valor FROM configuracion WHERE clave = 'fuentes_editoriales'")
				if row and row[0]:
					import json as _json
					try:
						datos = _json.loads(row[0])
					except Exception:
						datos = {}
					fuentes_mapa = datos.get('fuentes') or datos.get('portales') or {}
					ed_mapa = datos.get('editoriales') or {}
					id_map = {}
					for pid, f in fuentes_mapa.items():
						creds = {}
						for campo in ('nif', 'usuario', 'password'):
							cr = db.fetch_one("SELECT valor FROM configuracion WHERE clave = ?",
												(f'fuente_{pid}_{campo}',))
							creds[campo] = cr[0] if cr and cr[0] is not None else ''
						cur = db.connection.execute(
							"INSERT INTO editoriales_fuentes (nombre, plataforma, url, nif, usuario, password) VALUES (?,?,?,?,?,?)",
							(f.get('nombre') or pid, f.get('tipo', ''), f.get('url', ''),
							 creds['nif'], creds['usuario'], creds['password']))
						id_map[pid] = cur.lastrowid
					# formato plano: listas 'editoriales' dentro de cada fuente
					for pid, f in fuentes_mapa.items():
						for nombre_ed in (f.get('editoriales') or []):
							db.connection.execute(
								"INSERT OR IGNORE INTO editoriales (nombre, fuente_id) VALUES (?,?)",
								(str(nombre_ed).lower(), id_map[pid]))
							db.connection.execute(
								"UPDATE editoriales SET fuente_id = ? WHERE nombre = ?",
								(id_map[pid], str(nombre_ed).lower()))
					# formato viejo: bloque 'editoriales' con 'portal' + webs del IR
					for clave, ed in ed_mapa.items():
						fid = id_map.get(ed.get('portal') or ed.get('portal_info'))
						db.connection.execute(
							"INSERT OR IGNORE INTO editoriales (nombre, fuente_id, web_buscar, web_dominio) VALUES (?,?,?,?)",
							(str(clave).lower(), fid, ed.get('buscar', ''), ed.get('dominio', '')))
						if fid:
							db.connection.execute(
								"UPDATE editoriales SET fuente_id = ? WHERE nombre = ?",
								(fid, str(clave).lower()))
					db.connection.execute("DELETE FROM configuracion WHERE clave = 'fuentes_editoriales'")
					db.connection.execute("DELETE FROM configuracion WHERE clave LIKE 'fuente_%'")
				db.connection.commit()
				logging.info('Migración 062 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 062')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 063: fuente_reserva_id en editoriales — segunda fuente que
		# OBTENER intenta si la principal no encuentra el producto.
		try:
			existe = db.fetch_one(
				"SELECT name FROM sqlite_master WHERE type='table' AND name='editoriales'")
			cols_ed = {r[1] for r in (db.fetch_all("PRAGMA table_info(editoriales)") or [])}
			if existe and 'fuente_reserva_id' not in cols_ed:
				logging.info('Aplicando migración 063: fuente_reserva_id en editoriales')
				db.connection.execute(
					"ALTER TABLE editoriales ADD COLUMN fuente_reserva_id INTEGER"
					" REFERENCES editoriales_fuentes(id) ON DELETE SET NULL")
				db.connection.commit()
				logging.info('Migración 063 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 063')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 064: metacampos en productos — JSON con los metacampos de
		# Shopify elegidos en la ficha (demografía, género, subgénero, contenido...).
		try:
			existe = db.fetch_one(
				"SELECT name FROM sqlite_master WHERE type='table' AND name='productos'")
			cols_prod = {r[1] for r in (db.fetch_all("PRAGMA table_info(productos)") or [])}
			if existe and 'metacampos' not in cols_prod:
				logging.info('Aplicando migración 064: metacampos en productos')
				db.connection.execute(
					"ALTER TABLE productos ADD COLUMN metacampos TEXT")
				db.connection.commit()
				logging.info('Migración 064 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 064')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 065: vales de devolución en BD — sustituye a los JSON de
		# BORRADORES_DIR como fuente de verdad (saldo, estado e historial de
		# consumos). vales_usos guarda cada gasto parcial o total.
		try:
			db.connection.execute('''
				CREATE TABLE IF NOT EXISTS vales (
					id TEXT PRIMARY KEY,
					fecha TEXT NOT NULL,
					importe_cents INTEGER NOT NULL,
					importe_original_cents INTEGER NOT NULL,
					importe_restante_cents INTEGER NOT NULL,
					cliente_id INTEGER,
					cliente_nombre TEXT DEFAULT '',
					num_ticket_devolucion TEXT NOT NULL,
					usado INTEGER DEFAULT 0,
					reservado INTEGER DEFAULT 0,
					pedido_id INTEGER,
					num_ticket_venta_uso TEXT,
					fecha_uso TEXT
				)
			''')
			db.connection.execute('''
				CREATE TABLE IF NOT EXISTS vales_usos (
					id INTEGER PRIMARY KEY AUTOINCREMENT,
					vale_id TEXT NOT NULL REFERENCES vales(id),
					num_ticket_venta_uso TEXT NOT NULL,
					fecha TEXT NOT NULL,
					importe_cents INTEGER NOT NULL
				)
			''')
			db.connection.execute(
				'CREATE INDEX IF NOT EXISTS idx_vales_usos_vale ON vales_usos(vale_id)')
			db.connection.commit()
			logging.info('Migración 065 (vales en BD) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 065')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 066: num_vale (identificador legible secuencial) y nombre
		# (descripción, antes iba en el nombre del archivo JSON) en vales.
		try:
			cols_vales = {r[1] for r in (db.fetch_all("PRAGMA table_info(vales)") or [])}
			if 'num_vale' not in cols_vales:
				logging.info('Aplicando migración 066: num_vale y nombre en vales')
				db.connection.execute(
					'ALTER TABLE vales ADD COLUMN num_vale INTEGER')
				db.connection.execute(
					'ALTER TABLE vales ADD COLUMN nombre TEXT')
				# Numerar los vales existentes por orden de creación
				rows = db.fetch_all('SELECT id FROM vales ORDER BY fecha, rowid') or []
				for i, r in enumerate(rows, start=1):
					db.connection.execute(
						'UPDATE vales SET num_vale = ? WHERE id = ?', (i, r[0]))
				db.connection.commit()
				logging.info('Migración 066 (num_vale/nombre en vales) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 066')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 067: total_vales en cierres — el cierre guarda cuánto se
		# pagó con vales de devolución (forma de pago, no descuento) para que
		# el snapshot del cierre y su reimpresión lo reflejen siempre.
		try:
			cols_cierres = {r[1] for r in (db.fetch_all("PRAGMA table_info(cierres)") or [])}
			if 'total_vales' not in cols_cierres:
				logging.info('Aplicando migración 067: total_vales en cierres')
				db.connection.execute(
					'ALTER TABLE cierres ADD COLUMN total_vales INTEGER DEFAULT 0')
				db.connection.commit()
				logging.info('Migración 067 (total_vales en cierres) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 067')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 068: cola de sincronización de stock con Shopify — el log
		# de sync guarda el encargo pendiente (sku y cantidad objetivo) para
		# que un solo trabajador lo procese tras el commit y pueda reintentar
		# los fallos en vez de perderlos en silencio.
		try:
			cols_sync = {r[1] for r in (db.fetch_all("PRAGMA table_info(shopify_sync_log)") or [])}
			if cols_sync and 'sku' not in cols_sync:
				logging.info('Aplicando migración 068: cola de sync en shopify_sync_log')
				db.connection.execute('ALTER TABLE shopify_sync_log ADD COLUMN sku TEXT')
				db.connection.execute('ALTER TABLE shopify_sync_log ADD COLUMN cantidad INTEGER')
				db.connection.execute('ALTER TABLE shopify_sync_log ADD COLUMN reintentos INTEGER DEFAULT 0')
				db.connection.commit()
				logging.info('Migración 068 (cola sync en shopify_sync_log) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 068')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 069: rebaja de Shopify en la ficha de producto — guarda si
		# el producto lleva "Aplicar rebaja" y su porcentaje (en centésimas de
		# punto: 500 = 5 %). NULL significa "aún sin configurar", así la ficha
		# puede proponer el valor por defecto de manga/cómic sin pisar la
		# decisión guardada por el usuario.
		try:
			cols_rebaja = {r[1] for r in (db.fetch_all("PRAGMA table_info(productos)") or [])}
			if 'shopify_rebaja_activa' not in cols_rebaja:
				logging.info('Aplicando migración 069: campos de rebaja Shopify en productos')
				db.connection.execute('ALTER TABLE productos ADD COLUMN shopify_rebaja_activa INTEGER')
				db.connection.execute('ALTER TABLE productos ADD COLUMN shopify_descuento_porcentaje INTEGER')
				db.connection.commit()
				logging.info('Migración 069 (rebaja Shopify en productos) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 069')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 070: grupo de metacampos por tipo — dice qué juego de
		# metacampos de Shopify lleva cada tipo ('comic', 'juego'...).
		# NULL/vacío = el tipo no usa metacampos. Reemplaza la detección por
		# nombre de tipo/categoría.
		try:
			cols_meta = {r[1] for r in (db.fetch_all("PRAGMA table_info(tipos)") or [])}
			if 'metacampos_grupo' not in cols_meta:
				logging.info('Aplicando migración 070: metacampos_grupo en tipos')
				db.connection.execute("ALTER TABLE tipos ADD COLUMN metacampos_grupo TEXT")
				db.connection.commit()
				logging.info('Migración 070 (metacampos_grupo en tipos) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 070')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 071: rellena metacampos_grupo UNA SOLA VEZ en los tipos que
		# ya usaban metacampos (Manga/Cómic -> 'comic', Juego de mesa -> 'juego').
		# Solo los vacíos y solo la primera vez: marca 'mig071_metacampos_grupo'
		# en configuracion para respetar lo que el usuario cambie a mano después.
		try:
			cols_meta = {r[1] for r in (db.fetch_all("PRAGMA table_info(tipos)") or [])}
			ya = db.fetch_one(
				"SELECT valor FROM configuracion WHERE clave = 'mig071_metacampos_grupo'")
			if 'metacampos_grupo' in cols_meta and not ya:
				db.connection.execute(
					"""UPDATE tipos SET metacampos_grupo = 'comic'
					   WHERE (metacampos_grupo IS NULL OR metacampos_grupo = '')
					     AND LOWER(TRIM(nombre)) IN ('manga', 'comic', 'cómic')""")
				db.connection.execute(
					"""UPDATE tipos SET metacampos_grupo = 'juego'
					   WHERE (metacampos_grupo IS NULL OR metacampos_grupo = '')
					     AND LOWER(TRIM(nombre)) IN ('juego de mesa')""")
				db.connection.execute(
					"""INSERT INTO configuracion (clave, valor)
					   VALUES ('mig071_metacampos_grupo', '1')
					   ON CONFLICT(clave) DO UPDATE SET valor = '1'""")
				db.connection.commit()
				logging.info('Migración 071 (metacampos_grupo inicial en tipos) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 071')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 072: tickets regalo — documento volátil con código de
		# barras propio (EAN-13 interno, prefijo 97) que permite cambios sin
		# mostrar precios. Cuelga de tickets, tiene caducidad contada desde
		# la fecha de la venta (no de cada impresión) y estado propio.
		try:
			db.connection.execute('''
				CREATE TABLE IF NOT EXISTS tickets_regalo (
					id INTEGER PRIMARY KEY AUTOINCREMENT,
					codigo TEXT NOT NULL UNIQUE,
					ticket_id INTEGER NOT NULL REFERENCES tickets(id),
					fecha_emision DATETIME DEFAULT CURRENT_TIMESTAMP,
					fecha_caducidad TEXT NOT NULL,
					estado TEXT NOT NULL DEFAULT 'activo',
					usuario_id INTEGER,
					cajero TEXT,
					fecha_uso TEXT,
					num_ticket_uso TEXT
				)
			''')
			db.connection.execute(
				'CREATE INDEX IF NOT EXISTS idx_tickets_regalo_codigo ON tickets_regalo(codigo)')
			db.connection.execute(
				'CREATE INDEX IF NOT EXISTS idx_tickets_regalo_ticket ON tickets_regalo(ticket_id)')
			# Días de validez por defecto, editable desde configuración
			db.connection.execute(
				"INSERT OR IGNORE INTO configuracion (clave, valor) VALUES ('ticket_regalo_dias', '30')")
			db.connection.commit()
			logging.info('Migración 072 (tickets_regalo) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 072')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 073: plantillas propias del ticket regalo, editables
		# igual que ticket_header_venta/footer_venta. INSERT OR IGNORE
		# respeta cualquier texto que el usuario ya haya personalizado.
		try:
			db.connection.execute(
				"INSERT OR IGNORE INTO configuracion (clave, valor) "
				"VALUES ('ticket_header_regalo', 'KOOL DREAMS\nUn regalo para ti')")
			db.connection.execute(
				"INSERT OR IGNORE INTO configuracion (clave, valor) "
				"VALUES ('ticket_footer_regalo', 'Solo válido para cambios\npresentando este ticket.')")
			db.connection.commit()
			logging.info('Migración 073 (plantillas ticket regalo) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 073')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 074: texto explicativo del ticket regalo como clave
		# de configuración (editable); el generador ya no lleva el texto
		# literal en el código.
		try:
			db.connection.execute(
				"INSERT OR IGNORE INTO configuracion (clave, valor) "
				"VALUES ('ticket_regalo_texto', 'Presenta este ticket para cambios.\n"
				"Sin él no se admiten cambios.')")
			db.connection.commit()
			logging.info('Migración 074 (texto ticket regalo) aplicada')
		except Exception:
			logging.exception('Error aplicando migración 074')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Check existence
		existing = []
		try:
			rows = db.fetch_all("SELECT name FROM sqlite_master WHERE type='table'")
			existing = [r[0] for r in rows or []]
		except Exception:
			logging.exception('Error leyendo sqlite_master')

		missing = [t for t in required_tables if t not in existing]

		if missing:
			logging.info(f"Tablas faltantes detectadas: {missing}. Aplicando migraciones.")
			sql = _read_migrations_sql()
			try:
				# execute whole script
				cur = db.connection.cursor()
				cur.executescript(sql)
				db.connection.commit()
				logging.info('Migraciones aplicadas correctamente')
			except Exception:
				logging.exception('Error aplicando migraciones')
				try:
					db.connection.rollback()
				except Exception:
					pass
				raise

		# After base migrations, ensure num_ticket column is TEXT; if it's INTEGER, apply specific migration
		try:
			rows = db.fetch_all("PRAGMA table_info('tickets')")
			# rows have columns: cid, name, type, notnull, dflt_value, pk
			col_type = None
			for r in rows or []:
				if r[1] == 'num_ticket':
					col_type = (r[2] or '').upper()
					break
			if col_type and 'INT' in col_type:
				# apply migration file 002 if present
				mig_path = MIGRACIONES_DIR / '002_num_ticket_text.sql'
				if mig_path.exists():
					try:
						logging.info('num_ticket column is INTEGER; applying 002_num_ticket_text.sql migration')
						cur = db.connection.cursor()
						cur.executescript(mig_path.read_text(encoding='utf-8'))
						db.connection.commit()
						logging.info('Migration 002 applied successfully')
					except Exception:
						logging.exception('Error applying migration 002')
						try:
							db.connection.rollback()
						except Exception:
							pass
				else:
					logging.warning('Migration file 002_num_ticket_text.sql not found; skipping')
		except Exception:
			logging.exception('Error checking/updating tickets.num_ticket type')

		# Migration 003: tabla devoluciones + columna total_devoluciones en clientes
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('clientes')") or [])]
			if 'total_devoluciones' not in cols:
				mig_path = MIGRACIONES_DIR / '003_devoluciones.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 003: devoluciones')
					db.connection.execute('ALTER TABLE clientes ADD COLUMN total_devoluciones INTEGER DEFAULT 0')
					db.connection.execute('''CREATE TABLE IF NOT EXISTS devoluciones (
						id          INTEGER PRIMARY KEY AUTOINCREMENT,
						ticket_id   INTEGER NOT NULL,
						cliente_id  INTEGER,
						cajero      TEXT,
						total_cents INTEGER NOT NULL DEFAULT 0,
						created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
						FOREIGN KEY(ticket_id)  REFERENCES tickets(id),
						FOREIGN KEY(cliente_id) REFERENCES clientes(id)
					)''')
					db.connection.commit()
					logging.info('Migración 003 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 003')

		# Migration 004: Control de Presencia
		try:
			rows = db.fetch_all("SELECT name FROM sqlite_master WHERE type='table' AND name='presencia'")
			if not rows:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '004_presencia.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 004: control de presencia')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 004 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 004')

		# Migration 005: Sistema de Favoritos (Colores e Iconos + tabla favoritos)
		try:
			# 1. Columnas color e icono en categorias y tipos
			for table in ['categorias', 'tipos']:
				cols = [r[1] for r in (db.fetch_all(f"PRAGMA table_info('{table}')") or [])]
				if 'color' not in cols:
					logging.info(f'Añadiendo columna color a {table}')
					db.connection.execute(f'ALTER TABLE {table} ADD COLUMN color TEXT')
				if 'icono' not in cols:
					logging.info(f'Añadiendo columna icono a {table}')
					db.connection.execute(f'ALTER TABLE {table} ADD COLUMN icono TEXT')
			
			# 2. Tabla favoritos
			db.connection.execute('''CREATE TABLE IF NOT EXISTS favoritos (
				id          INTEGER PRIMARY KEY AUTOINCREMENT,
				producto_id INTEGER NOT NULL,
				nombre      TEXT,
				posicion    INTEGER,
				created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
				FOREIGN KEY(producto_id) REFERENCES productos(id) ON DELETE CASCADE
			)''')
			
			db.connection.commit()
			logging.info('Migración 005 (Favoritos) aplicada correctamente o ya existente')
		except Exception:
			logging.exception('Error aplicando migración 005')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 010: Columna mapeo_colores en proveedores
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('proveedores')") or [])]
			if 'mapeo_colores' not in cols:
				logging.info('Aplicando migración 010: mapeo_colores en proveedores')
				db.connection.execute('ALTER TABLE proveedores ADD COLUMN mapeo_colores TEXT')
				db.connection.commit()
				logging.info('Migración 010 (mapeo_colores) aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 010')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 011: Columna coste_medio en produccion_stock_colores_tallas
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('produccion_stock_colores_tallas')") or [])]
			if 'coste_medio' not in cols:
				logging.info('Aplicando migración 011: coste_medio en produccion_stock_colores_tallas')
				db.connection.execute('ALTER TABLE produccion_stock_colores_tallas ADD COLUMN coste_medio INTEGER DEFAULT 0')
				db.connection.commit()
				logging.info('Migración 011 (coste_medio) aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 011')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 014: Columna mapeo_tallas en proveedores
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('proveedores')") or [])]
			if 'mapeo_tallas' not in cols:
				logging.info('Aplicando migración 014: mapeo_tallas en proveedores')
				db.connection.execute("ALTER TABLE proveedores ADD COLUMN mapeo_tallas TEXT DEFAULT '{}'")
				db.connection.commit()
				logging.info('Migración 014 (mapeo_tallas) aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 014')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 035: Saneamiento de vínculos huérfanos en stock base (talla_id / color_id NULL)
		try:
			logging.info('Comprobando integridad de stock base (Migración 035)...')
			# 1. Reparar talla_id usando el nombre de la talla (limpiando espacios)
			db.connection.execute("""
				UPDATE produccion_stock_colores_tallas
				SET talla_id = (
					SELECT id FROM produccion_tallas 
					WHERE TRIM(UPPER(produccion_tallas.nombre)) = TRIM(UPPER(produccion_stock_colores_tallas.talla))
					LIMIT 1
				)
				WHERE talla_id IS NULL AND talla IS NOT NULL AND talla != ''
			""")
			
			# 2. Reparar color_id usando el nombre del color (limpiando espacios)
			# Nota: Solo si color_id es NULL pero tenemos el nombre del color en alguna parte o podemos deducirlo.
			# En esta tabla el color_id es obligatorio, pero si hubiera basura, lo intentamos rescatar.
			db.connection.execute("""
				UPDATE produccion_stock_colores_tallas
				SET color_id = (
					SELECT id FROM produccion_colores 
					WHERE TRIM(UPPER(produccion_colores.nombre)) = (
						SELECT TRIM(UPPER(c.nombre)) FROM produccion_colores c WHERE c.id = color_id
					)
					LIMIT 1
				)
				WHERE color_id IS NULL
			""")
			
			db.connection.commit()
			logging.info('Migración 035 (Saneamiento de stock) finalizada con éxito.')
		except Exception:
			logging.exception('Error aplicando migración 035 (Saneamiento)')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 036: Refuerzo de Foreign Keys (Cursiva en DB Browser)
		try:
			# Comprobar si ya tenemos las FKs reales (buscando 'REFERENCES' en el SQL de creación)
			schema = db.fetch_one("SELECT sql FROM sqlite_master WHERE type='table' AND name='produccion_stock_colores_tallas'")
			if schema and 'REFERENCES produccion_tallas' not in schema[0]:
				logging.info('Aplicando migración 036: Reforzando Foreign Keys en stock base...')
				
				with db.transaction() as cur:
					# 1. Crear tabla nueva con estructura robusta
					cur.execute("""
						CREATE TABLE produccion_stock_colores_tallas_new (
							id INTEGER PRIMARY KEY AUTOINCREMENT,
							tipo_id INTEGER NOT NULL,
							variante_id INTEGER,
							color_id INTEGER,
							talla TEXT,
							sku TEXT,
							cantidad INTEGER DEFAULT 0,
							coste_medio INTEGER DEFAULT 0,
							talla_id INTEGER,
							FOREIGN KEY (tipo_id) REFERENCES tipos(id) ON DELETE CASCADE,
							FOREIGN KEY (variante_id) REFERENCES tipos_variantes(id) ON DELETE CASCADE,
							FOREIGN KEY (color_id) REFERENCES produccion_colores(id) ON DELETE CASCADE,
							FOREIGN KEY (talla_id) REFERENCES produccion_tallas(id) ON DELETE SET NULL
						)
					""")
					
					# 2. Migrar datos
					cur.execute("""
						INSERT INTO produccion_stock_colores_tallas_new 
						(id, tipo_id, variante_id, color_id, talla, sku, cantidad, coste_medio, talla_id)
						SELECT id, tipo_id, variante_id, color_id, talla, sku, cantidad, coste_medio, talla_id
						FROM produccion_stock_colores_tallas
					""")
					
					# 3. Intercambiar tablas
					cur.execute("DROP TABLE produccion_stock_colores_tallas")
					cur.execute("ALTER TABLE produccion_stock_colores_tallas_new RENAME TO produccion_stock_colores_tallas")
					
					# 4. Recrear índice de SKU (importante para rendimiento)
					cur.execute("CREATE INDEX IF NOT EXISTS idx_stock_base_sku ON produccion_stock_colores_tallas(sku)")
					
				logging.info('Migración 036 (Foreign Keys) aplicada correctamente.')
		except Exception:
			logging.exception('Error aplicando migración 036 (Refuerzo FKs)')

		# Migración 037: Añadir tipo_id y variante_id a produccion_disenos_metodos
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('produccion_disenos_metodos')") or [])]
			if 'variante_id' not in cols:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '037_disenos_metodos_variantes.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 037: tipo_id/variante_id en produccion_disenos_metodos')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 037 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 037')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 038: usuario_id en stock_movements
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('stock_movements')") or [])]
			if 'usuario_id' not in cols:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '038_add_usuario_to_stock_movements.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 038: usuario_id en stock_movements')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 038 aplicada correctamente')
			else:
				logging.info('Migración 038 ya existente en base de datos')
		except Exception:
			logging.exception('Error aplicando migración 038')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 015: tipos_variantes
		try:
			rows = db.fetch_all("SELECT name FROM sqlite_master WHERE type='table' AND name='tipos_variantes'")
			if not rows:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '015_tipos_variantes.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 015: tipos_variantes')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 015 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 015')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 017: requerimientos en tipos_variantes
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('tipos_variantes')") or [])]
			if 'requiere_talla' not in cols:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '017_tipos_variantes_requerimientos.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 017: requiere_talla/color en tipos_variantes')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 017 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 017')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 039: Agrupación de tallas en producción
		try:
			rows = db.fetch_all("SELECT name FROM sqlite_master WHERE type='table' AND name='produccion_tallas_grupo_items'")
			if not rows:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '039_produccion_tallas_grupos.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 039: Agrupación de tallas en producción (N:M)')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 039 aplicada correctamente')
			else:
				# Si la tabla existe, asegurar que la columna grupo_talla_id está en tipos_variantes
				cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('tipos_variantes')") or [])]
				if 'grupo_talla_id' not in cols:
					logging.info('Añadiendo columna grupo_talla_id a tipos_variantes (parche 039)')
					db.connection.execute('ALTER TABLE tipos_variantes ADD COLUMN grupo_talla_id INTEGER REFERENCES produccion_tallas_grupos(id) ON DELETE SET NULL')
					db.connection.commit()
				logging.info('Migración 039 ya existente o actualizada en base de datos')
		except Exception:
			logging.exception('Error aplicando migración 039')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 018: permiso_cajon en usuarios
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('usuarios')") or [])]
			if 'permiso_cajon' not in cols:
				logging.info('Aplicando migración 018: permiso_cajon en usuarios')
				db.connection.execute('ALTER TABLE usuarios ADD COLUMN permiso_cajon INTEGER DEFAULT 0')
				db.connection.commit()
				logging.info('Migración 018 (permiso_cajon) aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 018')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 019: campo origen en produccion_ordenes
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('produccion_ordenes')") or [])]
			if 'origen' not in cols:
				logging.info('Aplicando migración 019: origen en produccion_ordenes')
				db.connection.execute("ALTER TABLE produccion_ordenes ADD COLUMN origen TEXT DEFAULT 'KOOL'")
				db.connection.commit()
				logging.info('Migración 019 (origen produccion_ordenes) aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 019')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 020: campo origen en produccion_lineas
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('produccion_lineas')") or [])]
			if 'origen' not in cols:
				logging.info('Aplicando migración 020: origen en produccion_lineas')
				db.connection.execute("ALTER TABLE produccion_lineas ADD COLUMN origen TEXT DEFAULT 'KOOL'")
				db.connection.commit()
				logging.info('Migración 020 (origen produccion_lineas) aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 020')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 021: campo talla_id en produccion_stock_colores_tallas (INTEGER)
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('produccion_stock_colores_tallas')") or [])]
			if 'talla_id' not in cols:
				logging.info('Aplicando migración 021: talla_id en produccion_stock_colores_tallas')
				db.connection.execute("ALTER TABLE produccion_stock_colores_tallas ADD COLUMN talla_id INTEGER")
				
				# Intentar sincronizar talla_id desde produccion_tallas comparando por nombre
				db.connection.execute("""
					UPDATE produccion_stock_colores_tallas
					SET talla_id = (
						SELECT id FROM produccion_tallas 
						WHERE produccion_tallas.nombre = produccion_stock_colores_tallas.talla
						LIMIT 1
					)
					WHERE talla_id IS NULL
				""")
				
				db.connection.commit()
				logging.info('Migración 021 (talla_id en produccion_stock_colores_tallas) aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 021')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migración 023: Tabla produccion_tipo_color_tallas y limpieza stock
		try:
			rows = db.fetch_all("SELECT name FROM sqlite_master WHERE type='table' AND name='produccion_tipo_color_tallas'")
			if not rows:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '023_matriz_config_table.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 023: Tabla produccion_tipo_color_tallas y limpieza stock')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 023 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 023')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 027: campo lore_recompensa en niveles_fidelidad
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('niveles_fidelidad')") or [])]
			if 'lore_recompensa' not in cols:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '027_lore_recompensa.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 027: lore_recompensa en niveles_fidelidad')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 027 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 027')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 028: columnas de descuento en niveles_fidelidad (codigo_recompensa, descuento_tipo, descuento_valor)
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('niveles_fidelidad')") or [])]
			if 'codigo_recompensa' not in cols:
				logging.info('Aplicando migración 028: columnas de descuento en niveles_fidelidad')
				db.connection.execute('ALTER TABLE niveles_fidelidad ADD COLUMN codigo_recompensa TEXT')
				db.connection.execute('ALTER TABLE niveles_fidelidad ADD COLUMN descuento_tipo TEXT')
				db.connection.execute('ALTER TABLE niveles_fidelidad ADD COLUMN descuento_valor REAL')
				db.connection.commit()
				logging.info('Migración 028 (descuento en niveles_fidelidad) aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 028')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 029: tabla pedidos_clientes
		try:
			rows = db.fetch_all("SELECT name FROM sqlite_master WHERE type='table' AND name='pedidos_clientes'")
			if not rows:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '029_pedidos_clientes.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 029: pedidos_clientes')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 029 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 029')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 030: refactor pedidos_clientes v2 (lines)
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('pedidos_clientes')") or [])]
			if 'contacto_email' not in cols:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '030_pedidos_clientes_v2.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 030: pedidos_clientes_v2')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 030 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 030')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 031: IDs de Tipo y Proveedor en líneas
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('pedidos_clientes_lines')") or [])]
			if 'tipo_id' not in cols:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '031_pedidos_v3.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 031: IDs de tipo/proveedor en pedidos')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 031 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 031')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 032: campo vale_id en pedidos_clientes
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('pedidos_clientes')") or [])]
			if cols and 'vale_id' not in cols:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '032_pedidos_vale_id.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 032: vale_id en pedidos_clientes')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 032 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 032')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 033: Google Drive Config
		try:
			cols = db.fetch_all("SELECT clave FROM configuracion WHERE clave IN ('backup_drive_enabled', 'backup_drive_folder_name')")
			if not cols or len(cols) < 2:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '033_google_drive_config.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 033: Google Drive Config')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 033 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 033')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 034: Personalización visual de usuarios (ui_color, banner_path)
		try:
			cols = [r[1] for r in (db.fetch_all("PRAGMA table_info('usuarios')") or [])]
			if 'ui_color' not in cols:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '034_usuarios_visual_customization.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 034: ui_color/banner_path en usuarios')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 034 aplicada correctamente')
		except Exception:
			logging.exception('Error aplicando migración 034')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 040: Módulo Shopify (Mapping y Sync Log)
		try:
			rows = db.fetch_all("SELECT name FROM sqlite_master WHERE type='table' AND name='shopify_product_mapping'")
			if not rows:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '040_shopify_module.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 040: Módulo Shopify')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 040 aplicada correctamente')
			else:
				logging.info('Migración 040 ya existente en base de datos')
		except Exception:
			logging.exception('Error aplicando migración 040')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Migration 041: Mapeo de Fuentes Shopify a Tipos de Producto
		try:
			rows = db.fetch_all("SELECT name FROM sqlite_master WHERE type='table' AND name='shopify_source_type_mapping'")
			if not rows:
				mig_path = get_resource_path("kool_tpv", "base_datos", "migraciones") / '041_shopify_source_type_mapping.sql'
				if mig_path.exists():
					logging.info('Aplicando migración 041: Mapeo de Fuentes Shopify a Tipos')
					cur = db.connection.cursor()
					cur.executescript(mig_path.read_text(encoding='utf-8'))
					db.connection.commit()
					logging.info('Migración 041 aplicada correctamente')
			else:
				logging.info('Migración 041 ya existente en base de datos')
		except Exception:
			logging.exception('Error aplicando migración 041')
			try:
				db.connection.rollback()
			except Exception:
				pass

		# Validate again
		try:
			rows = db.fetch_all("SELECT name FROM sqlite_master WHERE type='table'")
			existing = [r[0] for r in rows or []]
		except Exception:
			logging.exception('Error leyendo sqlite_master post-migration')

		still_missing = [t for t in required_tables if t not in existing]
		if still_missing:
			logging.error(f"Después de migraciones faltan tablas críticas: {still_missing}")
			raise RuntimeError(f"Tablas críticas faltantes: {still_missing}")

	finally:
		try:
			db.close_connection()
		except Exception:
			pass
