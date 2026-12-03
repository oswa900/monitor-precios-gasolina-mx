import pytest
import requests

from gasolina_mx import descarga


class Respuesta:
    def __init__(self, contenido: bytes):
        self.content = contenido

    def raise_for_status(self):
        pass


@pytest.fixture(autouse=True)
def sin_esperas(monkeypatch):
    monkeypatch.setattr(descarga.time, "sleep", lambda s: None)


def test_json_cortado_con_200_se_reintenta(monkeypatch):
    respuestas = iter(
        [
            Respuesta(b'{"totalReg": 2, "features": [{"a": 1}'),  # cortado
            Respuesta(b'{"totalReg": 2, "features": [{"a": 1}]}'),  # incompleto
            Respuesta(b'{"totalReg": 2, "features": [{"a": 1}, {"a": 2}]}'),
        ]
    )
    monkeypatch.setattr(descarga.requests, "get", lambda *a, **k: next(respuestas))
    assert len(descarga.descargar_json("http://x")["features"]) == 2


def test_xml_invalido_agota_los_intentos(monkeypatch):
    monkeypatch.setattr(descarga.requests, "get", lambda *a, **k: Respuesta(b"<places><pla"))
    with pytest.raises(descarga.DescargaFallida):
        descarga.descargar_xml("http://x", intentos=3)


def test_error_de_red_se_reintenta(monkeypatch, precios_xml):
    llamadas = []

    def get(*a, **k):
        llamadas.append(1)
        if len(llamadas) == 1:
            raise requests.ConnectionError("sin red")
        return Respuesta(precios_xml)

    monkeypatch.setattr(descarga.requests, "get", get)
    assert descarga.descargar_xml("http://x") == precios_xml
    assert len(llamadas) == 2
