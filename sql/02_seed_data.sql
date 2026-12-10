INSERT INTO proveedores (nombre_comercial, rif, ciudad_base, despacha_la_guaira, especialidad_principal, plan) VALUES
('Insumos Quirúrgicos Vargas C.A.', 'J-40123456-1', 'La Guaira', TRUE, 'UCI', 'prioritario'),
('OsteoMed Venezuela C.A.', 'J-30987654-2', 'Caracas', TRUE, 'TRAUMATOLOGIA', 'prioritario'),
('Distribuidora Médica El Ávila', 'J-29456123-8', 'Caracas', TRUE, 'UCI', 'gratuito'),
('CardioVascular Supply C.A.', 'J-41222333-9', 'Caracas', FALSE, 'CARDIOLOGIA', 'gratuito');

INSERT INTO insumos_catalogo (nombre_normalizado, categoria, unidad_medida, precio_referencia_usd) VALUES
('Cateter Venoso Central Triple Lumen 7Fr', 'UCI', 'kit', 45.00),
('Tubo Endotraqueal Con Balon 7.5mm', 'UCI', 'unidad', 6.50),
('Clavo Intramedular Tibia 9x320mm', 'TRAUMATOLOGIA', 'unidad', 380.00),
('Valvula Hidrocefalia Presion Media', 'NEUROCIRUGIA', 'unidad', 620.00);

INSERT INTO solicitudes (insumo_id, descripcion_libre, cantidad, hospital_origen, urgencia, estado, creado_en) VALUES
(1, 'Kit cateter venoso central 7Fr urgentísimo UCI', 1, 'Hospital José María Vargas - La Guaira', 'inmediata_uci', 'abierta', NOW() - INTERVAL '45 minutes'),
(3, 'Clavo intramedular tibia 9x320 con pernos de bloqueo', 1, 'Hospital Rafael Medina Jiménez - Pariata', 'cirugia_programada', 'adjudicada', NOW() - INTERVAL '3 hours'),
(2, 'Tubo endotraqueal 7.5 sin refuerzo', 3, 'Hospital José María Vargas - La Guaira', 'inmediata_uci', 'abierta', NOW() - INTERVAL '20 minutes'),
(4, 'Válvula derivación ventriculoperitoneal presión media', 1, 'Hospital Rafael Medina Jiménez - Pariata', '24_horas', 'abierta', NOW() - INTERVAL '15 minutes');

-- Cotizaciones con distintos tiempos de respuesta (simulados respecto a creado_en de cada solicitud)
INSERT INTO cotizaciones (solicitud_id, proveedor_id, precio_unitario_usd, disponibilidad, marca_ofertada, aceptada, creado_en) VALUES
(1, 1, 48.00, 'inmediata_local', 'Arrow', FALSE, NOW() - INTERVAL '38 minutes'),
(1, 3, 42.50, 'despacho_2h', 'B. Braun', FALSE, NOW() - INTERVAL '20 minutes'),
(2, 2, 365.00, 'despacho_2h', 'Synthes', TRUE, NOW() - INTERVAL '2 hours 40 minutes'),
(3, 1, 7.00, 'inmediata_local', 'Rusch', FALSE, NOW() - INTERVAL '14 minutes');
-- Nota: La solicitud 4 queda intencionalmente sin cotizaciones para probar alertas de demanda desatendida