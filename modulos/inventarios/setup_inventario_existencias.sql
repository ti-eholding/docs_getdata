-- ============================================================
-- SETUP INVENTARIO EXISTENCIAS
-- Aplica en orden. Cada paso está en su propio bloque BEGIN/COMMIT.
-- ============================================================


-- ============================================================
-- PASO 1: Ajustar tipos de columnas en inventarioexistencias
-- ============================================================
BEGIN;

ALTER TABLE inventarioexistencias
    ALTER COLUMN insumo_id TYPE INTEGER,
    ALTER COLUMN bodega_id TYPE BIGINT,
    ALTER COLUMN saldo     TYPE NUMERIC(15, 3);

COMMIT;


-- ============================================================
-- PASO 2: Crear índices únicos para manejo de lotes NULL/no-NULL
-- Necesarios para el upsert ON CONFLICT en recalculo histórico.
-- ============================================================
BEGIN;

-- Filas sin lote
CREATE UNIQUE INDEX IF NOT EXISTS uq_existencias_sin_lote
    ON inventarioexistencias (insumo_id, bodega_id)
    WHERE lote IS NULL;

-- Filas con lote
CREATE UNIQUE INDEX IF NOT EXISTS uq_existencias_con_lote
    ON inventarioexistencias (insumo_id, bodega_id, lote)
    WHERE lote IS NOT NULL;

COMMIT;


-- ============================================================
-- PASO 3: Eliminar trigger y funciones anteriores
-- ============================================================
BEGIN;

DROP TRIGGER IF EXISTS trg_update_inventario_existencias ON kardexes;
DROP FUNCTION IF EXISTS update_inventario_existencias();
DROP FUNCTION IF EXISTS recalcular_combos_por_componente(INT, BIGINT);
DROP FUNCTION IF EXISTS recalcular_inventario_existencias();

COMMIT;


-- ============================================================
-- PASO 4: Función auxiliar para recalcular saldo de combos
-- Se llama desde el trigger cada vez que cambia el saldo
-- de un componente.
-- ============================================================
BEGIN;

CREATE OR REPLACE FUNCTION recalcular_combos_por_componente(
    p_insumo_id INT,
    p_bodega_id BIGINT
)
RETURNS VOID AS $$
DECLARE
    v_combo   RECORD;
    v_saldo   NUMERIC;
BEGIN
    -- Buscar todos los combos activos que tengan este insumo como componente
    FOR v_combo IN
        SELECT DISTINCT ic.insumopadre_id
        FROM insumocombos ic
        JOIN insumos i ON i.id = ic.insumopadre_id
        WHERE ic.insumo_id      = p_insumo_id
          AND ic.estadoactivo   = true
          AND i.tipoproducto_id = 4  -- COMBO_PRODUCTO
    LOOP
        -- Saldo del combo = MIN( FLOOR(saldo_total_componente / cantidad_requerida) )
        -- Se suman todos los lotes del componente en esa bodega
        SELECT MIN(FLOOR(COALESCE(totales.total_saldo, 0) / ic.cantidad))
        INTO v_saldo
        FROM insumocombos ic
        LEFT JOIN (
            SELECT insumo_id, SUM(saldo) AS total_saldo
            FROM inventarioexistencias
            WHERE bodega_id = p_bodega_id
            GROUP BY insumo_id
        ) totales ON totales.insumo_id = ic.insumo_id
        WHERE ic.insumopadre_id = v_combo.insumopadre_id
          AND ic.estadoactivo   = true;

        v_saldo := GREATEST(COALESCE(v_saldo, 0), 0); -- nunca negativo

        UPDATE inventarioexistencias
        SET    saldo      = v_saldo,
               updated_at = NOW()
        WHERE  insumo_id = v_combo.insumopadre_id
          AND  bodega_id = p_bodega_id
          AND  lote IS NULL;

        IF NOT FOUND THEN
            INSERT INTO inventarioexistencias
                (insumo_id, bodega_id, lote, saldo, created_at, updated_at)
            VALUES
                (v_combo.insumopadre_id, p_bodega_id, NULL, v_saldo, NOW(), NOW());
        END IF;
    END LOOP;
END;
$$ LANGUAGE plpgsql;

COMMIT;


-- ============================================================
-- PASO 5: Función principal del trigger
--
-- INSERT en kardexes → actualiza saldo del insumo
--                    → recalcula combos que lo usen
--
-- UPDATE en kardexes → solo reacciona si cambia estado_id
--   estado activo → anulado (2 o 9): revierte el movimiento
--   anulado → estado activo:         reaaplica el movimiento
--
-- Reglas:
--   - Servicios (tipoproducto_id=3) y combos (4) se ignoran
--   - ABS(insumocantidad): el signo lo determina movimiento_id
--   - TIPOS_ENTRADA [1,2,4,13,14,15] → suma
--   - TIPOS_SALIDA  [3,5,6,7,16,17]  → resta
-- ============================================================
BEGIN;

CREATE OR REPLACE FUNCTION update_inventario_existencias()
RETURNS TRIGGER AS $$
DECLARE
    v_delta      NUMERIC;
    v_lote_new   VARCHAR;
    v_lote_old   VARCHAR;
    v_tipo_prod  SMALLINT;
BEGIN

    -- ----------------------------------------------------------------
    -- INSERT: nuevo kardex
    -- ----------------------------------------------------------------
    IF TG_OP = 'INSERT' THEN

        SELECT tipoproducto_id INTO v_tipo_prod FROM insumos WHERE id = NEW.insumo_id;
        IF v_tipo_prod IN (3, 4) THEN RETURN NEW; END IF;

        v_lote_new := NULLIF(TRIM(COALESCE(NEW.lote, '')), '');

        IF NEW.movimiento_id IN (1, 2, 4, 13, 14, 15) THEN
            v_delta :=  ABS(NEW.insumocantidad);
        ELSIF NEW.movimiento_id IN (3, 5, 6, 7, 16, 17) THEN
            v_delta := -ABS(NEW.insumocantidad);
        ELSE
            RETURN NEW;
        END IF;

        UPDATE inventarioexistencias
        SET    saldo = saldo + v_delta, updated_at = NOW()
        WHERE  insumo_id = NEW.insumo_id AND bodega_id = NEW.bodega_id
          AND ((v_lote_new IS NULL AND lote IS NULL) OR (v_lote_new IS NOT NULL AND lote = v_lote_new));

        IF NOT FOUND THEN
            INSERT INTO inventarioexistencias (insumo_id, bodega_id, saldo, lote, created_at, updated_at)
            VALUES (NEW.insumo_id, NEW.bodega_id, v_delta, v_lote_new, NOW(), NOW());
        END IF;

        PERFORM recalcular_combos_por_componente(NEW.insumo_id, NEW.bodega_id);

    -- ----------------------------------------------------------------
    -- UPDATE: cambio de estado (anulación / reactivación)
    -- ----------------------------------------------------------------
    ELSIF TG_OP = 'UPDATE' THEN

        IF OLD.estado_id = NEW.estado_id THEN RETURN NEW; END IF;

        SELECT tipoproducto_id INTO v_tipo_prod FROM insumos WHERE id = NEW.insumo_id;
        IF v_tipo_prod IN (3, 4) THEN RETURN NEW; END IF;

        v_lote_old := NULLIF(TRIM(COALESCE(OLD.lote, '')), '');
        v_lote_new := NULLIF(TRIM(COALESCE(NEW.lote, '')), '');

        -- Anulación: activo → anulado (estado 2 o 9)
        IF NEW.estado_id IN (2, 9) AND OLD.estado_id NOT IN (2, 9) THEN

            IF OLD.movimiento_id IN (1, 2, 4, 13, 14, 15) THEN
                v_delta := -ABS(OLD.insumocantidad);
            ELSIF OLD.movimiento_id IN (3, 5, 6, 7, 16, 17) THEN
                v_delta :=  ABS(OLD.insumocantidad);
            ELSE
                RETURN NEW;
            END IF;

            UPDATE inventarioexistencias
            SET    saldo = saldo + v_delta, updated_at = NOW()
            WHERE  insumo_id = OLD.insumo_id AND bodega_id = OLD.bodega_id
              AND ((v_lote_old IS NULL AND lote IS NULL) OR (v_lote_old IS NOT NULL AND lote = v_lote_old));

            PERFORM recalcular_combos_por_componente(OLD.insumo_id, OLD.bodega_id);

        -- Reactivación: anulado → activo
        ELSIF OLD.estado_id IN (2, 9) AND NEW.estado_id NOT IN (2, 9) THEN

            IF NEW.movimiento_id IN (1, 2, 4, 13, 14, 15) THEN
                v_delta :=  ABS(NEW.insumocantidad);
            ELSIF NEW.movimiento_id IN (3, 5, 6, 7, 16, 17) THEN
                v_delta := -ABS(NEW.insumocantidad);
            ELSE
                RETURN NEW;
            END IF;

            UPDATE inventarioexistencias
            SET    saldo = saldo + v_delta, updated_at = NOW()
            WHERE  insumo_id = NEW.insumo_id AND bodega_id = NEW.bodega_id
              AND ((v_lote_new IS NULL AND lote IS NULL) OR (v_lote_new IS NOT NULL AND lote = v_lote_new));

            IF NOT FOUND THEN
                INSERT INTO inventarioexistencias (insumo_id, bodega_id, saldo, lote, created_at, updated_at)
                VALUES (NEW.insumo_id, NEW.bodega_id, v_delta, v_lote_new, NOW(), NOW());
            END IF;

            PERFORM recalcular_combos_por_componente(NEW.insumo_id, NEW.bodega_id);

        END IF;

    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

COMMIT;


-- ============================================================
-- PASO 6: Crear el trigger en la tabla kardexes
-- ============================================================
BEGIN;

CREATE TRIGGER trg_update_inventario_existencias
AFTER INSERT OR UPDATE ON kardexes
FOR EACH ROW
EXECUTE FUNCTION update_inventario_existencias();

COMMIT;


-- ============================================================
-- PASO 7: Función de recalculo histórico completo
-- Borra todos los saldos y los reconstruye desde kardexes.
-- Ejecutar una sola vez después de aplicar el trigger,
-- o cuando se necesite resincronizar el inventario.
-- ============================================================
BEGIN;

CREATE OR REPLACE FUNCTION recalcular_inventario_existencias()
RETURNS SETOF inventarioexistencias AS $$
BEGIN
    TRUNCATE inventarioexistencias;

    -- Insumos y productos terminados (tipoproducto_id NOT IN 3, 4)
    INSERT INTO inventarioexistencias (insumo_id, bodega_id, lote, saldo, created_at, updated_at)
    SELECT
        k.insumo_id,
        k.bodega_id,
        NULLIF(TRIM(COALESCE(k.lote, '')), ''),
        SUM(
            CASE
                WHEN k.movimiento_id IN (1, 2, 4, 13, 14, 15) THEN  ABS(k.insumocantidad)
                WHEN k.movimiento_id IN (3, 5, 6, 7, 16, 17)  THEN -ABS(k.insumocantidad)
                ELSE 0
            END
        ),
        NOW(),
        NOW()
    FROM kardexes k
    JOIN insumos i ON i.id = k.insumo_id
    WHERE k.estado_id NOT IN (2, 9)
      AND i.tipoproducto_id NOT IN (3, 4)
    GROUP BY
        k.insumo_id,
        k.bodega_id,
        NULLIF(TRIM(COALESCE(k.lote, '')), '');

    -- Combos: saldo = MIN(FLOOR(saldo_componente / cantidad_requerida))
    INSERT INTO inventarioexistencias (insumo_id, bodega_id, lote, saldo, created_at, updated_at)
    SELECT
        ic.insumopadre_id,
        ie_totales.bodega_id,
        NULL,
        MIN(FLOOR(COALESCE(ie_totales.total_saldo, 0) / ic.cantidad)),
        NOW(),
        NOW()
    FROM insumocombos ic
    JOIN insumos i ON i.id = ic.insumopadre_id AND i.tipoproducto_id = 4
    JOIN (
        SELECT insumo_id, bodega_id, SUM(saldo) AS total_saldo
        FROM inventarioexistencias
        GROUP BY insumo_id, bodega_id
    ) ie_totales ON ie_totales.insumo_id = ic.insumo_id
    WHERE ic.estadoactivo = true
    GROUP BY ic.insumopadre_id, ie_totales.bodega_id;

    RETURN QUERY SELECT * FROM inventarioexistencias ORDER BY insumo_id, bodega_id;
END;
$$ LANGUAGE plpgsql;

COMMIT;


-- ============================================================
-- PASO 8: Ejecutar recalculo histórico
-- ⚠ Esto hace TRUNCATE de inventarioexistencias.
-- Hacer backup antes si es necesario:
--   CREATE TABLE inventarioexistencias_bak AS SELECT * FROM inventarioexistencias;
-- ============================================================
SELECT * FROM recalcular_inventario_existencias();
