from gasolina_mx import parseo, validacion


def test_precios_cada_fila_termina_en_un_solo_lugar(precios_xml):
    leidos = parseo.leer_precios(precios_xml)
    r = validacion.validar_precios(leidos)

    assert r.leidas == 17
    assert r.cuadra()
    assert r.duplicados_descartados == 1
    assert r.por_motivo == {
        "duplicado_en_conflicto": 2,
        "fuera_de_rango": 1,
        "producto_desconocido": 1,
        "id_invalido": 1,
        "precio_no_numerico": 1,
    }


def test_precios_validos_tienen_tipos_y_valores_correctos(precios_xml):
    r = validacion.validar_precios(parseo.leer_precios(precios_xml))
    validas = r.validas.set_index(["place_id", "producto"])["precio"]

    assert validas[(3, "regular")] == 24.0
    assert validas[(4, "regular")] == 25.0
    assert (2, "premium") not in validas.index  # conflicto 29 vs 29.50
    assert str(r.validas["place_id"].dtype) == "int64"


def test_rechazos_conservan_el_valor_original(precios_xml):
    r = validacion.validar_precios(parseo.leer_precios(precios_xml))
    no_numerico = r.rechazadas[r.rechazadas["motivo"] == "precio_no_numerico"]
    assert no_numerico["precio_texto"].tolist() == ["N/D"]


def test_estaciones_sin_coordenadas_se_rechazan(estaciones_xml):
    r = validacion.validar_estaciones(parseo.leer_estaciones(estaciones_xml))

    assert r.cuadra()
    assert r.por_motivo == {"coordenadas_vacias": 2}
    assert sorted(r.validas["place_id"]) == [1, 2, 3, 4, 5]


def test_estaciones_con_id_repetido_se_rechazan_todas():
    xml = b"""<places>
      <place place_id="1"><name>A</name><cre_id>x</cre_id>
        <location><x>-100.5</x><y>20.5</y></location></place>
      <place place_id="1"><name>B</name><cre_id>y</cre_id>
        <location><x>-99.5</x><y>20.5</y></location></place>
    </places>"""
    r = validacion.validar_estaciones(parseo.leer_estaciones(xml))
    assert len(r.validas) == 0
    assert r.por_motivo == {"id_duplicado": 2}
