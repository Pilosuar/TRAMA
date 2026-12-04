# TRAMA — Comercio electrónico con arquitectura híbrida en la nube

Sistema de comercio electrónico (catálogo público, carrito, checkout y panel de
administración) construido con **arquitectura híbrida de bases de datos**:

| Motor | Qué resuelve |
|---|---|
| **Supabase (PostgreSQL)** | Datos relacionales: `categorias`, `productos`, `clientes`, `ventas` con PK, FK y `NOT NULL`. RLS *deny-by-default*: solo el servidor (service key) lee y escribe. |
| **Firebase Auth** | Autenticación correo/contraseña, tokens y sesiones. |
| **Firebase Firestore** | Colecciones NoSQL: `usuarios/{uid}` (roles), `detalles/{id}` (venta con array anidado de productos) y `bitacora/{id}` (auditoría). |
| **Cloudinary** | Imágenes de productos. |

**Cruce SQL ↔ NoSQL con IDs comunes:** `ventas.detalle` guarda el id del documento
`detalles/{id}`; `detalles.venta_id` apunta a `ventas.id`; el `uid` de Auth es el id de
`usuarios/{uid}`; y `productos.id` viaja dentro del array del detalle.

Ambos motores se consumen por **API REST desde el servidor Django** (PostgREST con
service key; Firestore con API key + idToken). Ninguna clave de base de datos llega al
navegador.

## Estructura del repositorio

```
proyecto/
├── administracion/     # Panel admin: productos, usuarios/roles, ventas, bitácora
├── catalogo/           # Vitrina pública (catálogo, detalle de producto)
├── carrito/            # Carrito y checkout (crea venta + cliente + detalle)
├── proyecto/           # Settings, urls, wsgi de Django
├── firebase/           # firestore.rules (reglas de seguridad publicadas)
├── sql/                # Script SQL de las 4 tablas con PK/FK/NOT NULL
├── templates/  static/  resources/
├── requirements.txt    # Dependencias (Render: pip install -r requirements.txt)
└── .env.example        # Plantilla de variables de entorno (copiar a .env)
```

## Ejecutar en local

```bash
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt
copy .env.example .env         # y completar las claves reales
python manage.py migrate       # crea db.sqlite3 (sesiones Django)
python manage.py runserver
```

Variables requeridas en `.env`: `SUPABASE_URL`, `SUPABASE_KEY`,
`SUPABASE_SERVICE_KEY`, `FIREBASE_API_KEY`, `FIREBASE_PROJECT_ID`, `CLOUDINARY_URL`.
El archivo `.env` está en `.gitignore` y **nunca** se sube al repositorio.

## Roles y permisos

- Roles en Firestore `usuarios/{uid}`: `admin` (todo el panel) y `vendedor`
  (productos y ventas; sin acceso a usuarios ni bitácora).
- Sin rol válido → login rechazado; sin permiso → 403. Reglas Firestore:
  `bitacora` solo admin, `detalles` escritura anónima del checkout.

## Despliegue en Render

- **Build:** `pip install -r requirements.txt && python manage.py collectstatic --noinput`
- **Start:** `gunicorn proyecto.wsgi`
- Configurar en Render las mismas variables de entorno del `.env`.

## Documentación técnica

`Documento_Tecnico_Arquitectura_TRAMA.docx` (fuera del repo): justificación SQL vs
NoSQL, diagrama relacional, esquemas JSON de las 3 colecciones y diagrama de la
arquitectura cloud.
