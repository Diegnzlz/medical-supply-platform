-- Limpieza inicial para poder re-ejecutar el script en desarrollo
DROP TABLE IF EXISTS cotizaciones CASCADE;
DROP TABLE IF EXISTS solicitudes CASCADE;
DROP TABLE IF EXISTS insumos_catalogo CASCADE;
DROP TABLE IF EXISTS proveedores CASCADE;

-- 1. CASAS DE REPRESENTACIÓN Y PROVEEDORES
CREATE TABLE proveedores (
    id SERIAL PRIMARY KEY,
    nombre_comercial VARCHAR(120) NOT NULL,
    rif VARCHAR(20) UNIQUE NOT NULL,
    ciudad_base VARCHAR(60) NOT NULL,
    despacha_la_guaira BOOLEAN NOT NULL DEFAULT TRUE,
    especialidad_principal VARCHAR(50) NOT NULL,
    plan VARCHAR(20) NOT NULL DEFAULT 'gratuito'
        CHECK (plan IN ('gratuito', 'prioritario')),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. CATÁLOGO MAESTRO DE INSUMOS (Alimentado desde el ETL de la Fase 1)
CREATE TABLE insumos_catalogo (
    id SERIAL PRIMARY KEY,
    nombre_normalizado VARCHAR(150) NOT NULL,
    categoria VARCHAR(50) NOT NULL,
    unidad_medida VARCHAR(30) NOT NULL DEFAULT 'unidad',
    precio_referencia_usd NUMERIC(10, 2) CHECK (precio_referencia_usd > 0),
    activo BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (nombre_normalizado, categoria)
);

-- 3. SOLICITUDES HOSPITALARIAS (Pacientes / Familiares)
CREATE TABLE solicitudes (
    id SERIAL PRIMARY KEY,
    insumo_id INTEGER REFERENCES insumos_catalogo(id) ON DELETE SET NULL,
    descripcion_libre VARCHAR(200) NOT NULL,
    cantidad INTEGER NOT NULL DEFAULT 1 CHECK (cantidad > 0),
    hospital_origen VARCHAR(120) NOT NULL,
    urgencia VARCHAR(30) NOT NULL DEFAULT '24_horas'
        CHECK (urgencia IN ('inmediata_uci', '24_horas', 'cirugia_programada')),
    estado VARCHAR(20) NOT NULL DEFAULT 'abierta'
        CHECK (estado IN ('abierta', 'adjudicada', 'cerrada', 'cancelada')),
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. COTIZACIONES / OFERTAS DE PROVEEDORES
CREATE TABLE cotizaciones (
    id SERIAL PRIMARY KEY,
    solicitud_id INTEGER NOT NULL REFERENCES solicitudes(id) ON DELETE CASCADE,
    proveedor_id INTEGER NOT NULL REFERENCES proveedores(id) ON DELETE CASCADE,
    precio_unitario_usd NUMERIC(10, 2) NOT NULL CHECK (precio_unitario_usd > 0),
    disponibilidad VARCHAR(30) NOT NULL
        CHECK (disponibilidad IN ('inmediata_local', 'despacho_2h', 'bajo_pedido')),
    marca_ofertada VARCHAR(80),
    aceptada BOOLEAN NOT NULL DEFAULT FALSE,
    creado_en TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    -- Evita que un mismo proveedor cotice dos veces la misma solicitud
    UNIQUE (solicitud_id, proveedor_id)
);

-- ÍNDICES PARA CONSULTAS OPERATIVAS FRECUENTES
CREATE INDEX idx_solicitudes_estado_urgencia ON solicitudes (estado, urgencia);
CREATE INDEX idx_cotizaciones_solicitud ON cotizaciones (solicitud_id, precio_unitario_usd);
CREATE INDEX idx_cotizaciones_proveedor ON cotizaciones (proveedor_id);