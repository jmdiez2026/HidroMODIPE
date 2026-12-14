"""Pruebas locales adicionales para un proceso PyQGIS ya iniciado."""
from pathlib import Path
import json


def run(directorio_salida):
    import modipe_sig
    import numpy as np
    from osgeo import gdal, osr
    import processing
    from qgis.core import QgsProcessingFeedback

    out = Path(directorio_salida).resolve()
    out.mkdir(parents=True, exist_ok=True)
    ex = Path(modipe_sig.__file__).resolve().parent / "examples"
    crs = osr.SpatialReference()
    crs.ImportFromEPSG(25830)
    area = dict(CRS="EPSG:25830", EXTENT="350000,350400,4620000,4620400 [EPSG:25830]", RES=5)
    cat = str(ex / "demo_catalogo.csv")
    dem = str(ex / "demo_mdt.tif")

    def read_json(path):
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))

    def call(name, label, **params):
        report = out / (label + ".json")
        params["REPORT"] = str(report)
        if name not in ("catalogo", "umbrales"):
            params["OUT"] = str(out / (label + ".tif"))
        processing.run("modipe_sig:" + name, params, feedback=QgsProcessingFeedback())
        return read_json(report)

    def raster(path, bands=1, nx=80, x0=350000):
        src = gdal.Open(str(path))
        assert src and src.GetSpatialRef().IsSame(crs), str(path)
        assert (src.RasterXSize, src.RasterYSize, src.RasterCount) == (nx, 80, bands)
        np.testing.assert_allclose(src.GetGeoTransform(), [x0, 5, 0, 4620400, 0, -5], atol=1e-8, rtol=0)
        data = src.ReadAsArray().astype(float)
        assert np.isfinite(data).all()
        assert np.all(data != src.GetRasterBand(1).GetNoDataValue())
        return data

    s = call("catalogo", "catalogo", CAT=cat, **area)
    products = {p["native_m"]: p for p in s["products"]}
    assert len(s["entries"]) == 2 and set(products) == {5, 25}, s
    for res, cells in [(5, 6400), (25, 256)]:
        row = products[res]
        assert row["coverage_pct"] == 100 and row["estimated_cells"] == cells, row
    print("05 OK: cobertura 100 % a 5 y 25 m", flush=True)

    original = raster(dem)
    for i, label in enumerate(["oeste", "este"]):
        x0 = 350000 + 200 * i
        half = dict(area, EXTENT=f"{x0},{x0 + 200},4620000,4620400 [EPSG:25830]")
        info = call("recortar", label, INPUT=dem, METHOD=0, **half)
        assert info["celdas"] == 3200 and info["cobertura_pct"] == 100, info
        tile = raster(out / (label + ".tif"), nx=40, x0=x0)
        np.testing.assert_array_equal(tile, original[:, i * 40:(i + 1) * 40])
    print("08 OK: ambos recortes de 40 x 80 conservan todos los valores", flush=True)

    tiles = out / "teselas.csv"
    tiles.write_text("product,native_m,source\nMDT,5,oeste.tif\nMDT,5,este.tif\n", encoding="utf-8-sig")
    m = call("mosaico", "mosaico", CAT=str(tiles), PRODUCT="MDT", METHOD=0, **area)
    assert m["cobertura_pct"] == 100 and [r["new_cells"] for r in m["sources"]] == [3200, 3200], m
    np.testing.assert_array_equal(raster(out / "mosaico.tif"), original)
    print("10 OK: el mosaico de las dos teselas coincide con el MDT", flush=True)

    p0 = str(out / "p0.tif")
    nc = str(out / "nc.tif")
    qa = str(out / "qa.tif")
    t = call("umbrales", "umbrales", DEM=dem, CLC=str(ex / "demo_clc.tif"),
             HSG=str(ex / "demo_hsg.tif"), P0=p0, NC=nc, QA=qa, **area)
    assert t["cobertura_pct"] == 100 and t["celdas"] == 6400, t
    thresholds = raster(p0, 3)
    ref = raster(ex / "demo_p0_II_referencia.tif")
    np.testing.assert_array_equal(thresholds[0], ref)
    np.testing.assert_allclose(thresholds[1], ref * (10 / 4.2), rtol=0, atol=1e-8)
    np.testing.assert_allclose(thresholds[2], ref * (10 / 23), rtol=0, atol=1e-8)
    np.testing.assert_allclose(raster(nc, 3), 5080 / (thresholds + 50.8), rtol=0, atol=1e-8)
    raster(qa, 2)
    print("02 OK: 6400 celdas idénticas a P0 II de referencia, humedad y NC correctos", flush=True)

    # Reproject the geographic demo polygons back to the same grid, as CLC.
    zones = read_json(ex / "demo_zonas.geojson")
    for feature in zones["features"]:
        feature["properties"]["clc"] = 311
    polygons = out / "clc.geojson"
    polygons.write_text(json.dumps(zones), encoding="utf-8")
    vec = call("umbrales", "vec", CLC_VECTOR=str(polygons), CLC_FIELD="clc",
               DEM=dem, HSG=str(ex/"demo_hsg.tif"), P0=str(out/"vec_p0.tif"),
               NC=str(out/"vec_nc.tif"), QA=str(out/"vec_qa.tif"), **area)
    assert abs(vec["cobertura_pct"] - 100 * 1195 / 6400) < 1e-8, vec
    vec_ds = gdal.Open(str(out / "vec_p0.tif"))
    band = vec_ds.GetRasterBand(1)
    assert np.count_nonzero(band.ReadAsArray() != band.GetNoDataValue()) == 1195

    ref_d8 = read_json(ex / "demo_balance_referencia.json")
    d = call("d8", "balance", DEM=dem, PARAM=p0, MODE=0, J=1, P=50,
             CAP=str(ex / "demo_capa.tif"))
    for key, value in ref_d8.items():
        if isinstance(value, bool):
            assert d[key] == value, key
        else:
            np.testing.assert_allclose(d[key], value, atol=1e-6, rtol=0, err_msg=key)
    maps = raster(out / "balance.tif", 10)
    for band, key in [(2, "infiltracion_L"), (3, "capturada_L"), (5, "salida_L"),
                      (6, "excedente_depresiones_L")]:
        np.testing.assert_allclose(maps[band].sum(), ref_d8[key], atol=1e-6, rtol=0, err_msg=key)
    print("03 OK: balance D8 y sumas ráster coinciden con la referencia", flush=True)
    summary = dict(algoritmos=["05", "08", "10", "02", "03"], celdas_p0_identicas=6400,
                   mosaico_celdas_identicas=6400, balance={k: d[k] for k in ref_d8})
    (out / "controles.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
