"""Cropland area per ADM2 district in each GMID drought-month share class (SPEI-3 and SPEI-6).

Input
    data/interim/SPEI-<scale>_indicators/<label>/<label>_drought_month_share_class.tif   (step 04; 0.1 deg,
        classes 1-4, nodata 0; default labels SPEI-3_wet_end_12-05_below_-1.5 and SPEI-6_all_months_below_-1.5)
    data/input/cropmasks/AF_109_Cropland_2022.tif   (cropland 0/1, 0.0025 deg)
    data/input/admin_boundaries/afg_adm2_districts_401.gpkg   (ADM2, 401 districts, COD V_02 2021-11-17)

Output
    data/output/cropland_by_drought_class/adm2_cropland_by_drought_class.gpkg   (layer "adm2", ADM2 polygons)
    data/output/cropland_by_drought_class/adm2_cropland_by_drought_class.csv    (same table, no geometry)

Method
    - Work grid: a 0.0025 deg grid nested in the 0.1 deg class grid (40 x 40 sub-cells per class cell). The mask is
      reprojected onto it with average resampling (nodata counted as 0), giving the mask fraction per sub-cell. Cropland 2022 already lies
      on this grid, so its values stay 0 / 1; a mask on another grid (e.g. 30 m pastoral land) becomes a fraction.
    - Each sub-cell takes the class of the 0.1 deg cell it lies in, and the ADM2 district that contains its centre.
    - Sub-cell area comes from the WGS84 ellipsoid (pyproj.Geod), per grid row.
    - Mask area (ha) = sum of fraction x sub-cell area, per district and class.

Columns (prefix s3 / s6 = SPEI scale of the label)
    cropland_ha          cropland in the district (ha); named <name>_ha for another mask
    s3_c1_ha .. s3_c4_ha cropland in drought class 1-4 (ha). Classes from step 04 (scheme "expected"): drought-month
                         share as a multiple of the 6.7 % expected in a stable climate: 1 = <= 1x, 2 = 1-1.5x,
                         3 = 1.5-2x, 4 = > 2x (bounds 6.68 / 10.02 / 13.36 %)
    s3_c1_pct .. c4_pct  share of the district's classed cropland in each class (%); empty if the district has none
    s3_c34_pct           share in classes 3 and 4 (> 10 % drought months)
    s3_dom_cls           class holding the most cropland in the district (0 if the district has no classed cropland)
    s3_weighted_ha       drought-weighted cropland: 0 x c1 + 1 x c2 + 1.5 x c3 + 2 x c4 (ha)
    s3_weighted_idx      s3_weighted_ha / cropland_ha: weighted drought intensity independent of district size,
                         0 (all in class 1) to 2 (all in class 4); empty if the district has no cropland

    Cropland in 0.1 deg cells without a class (class raster nodata) is not in any class column, so c1-c4 then add up
    to less than cropland_ha. Its national total is printed as a check (0 ha for the current inputs).

Usage
    python scripts/SPEI-3/05_cropland_by_drought_class_adm2.py
    python scripts/SPEI-3/05_cropland_by_drought_class_adm2.py --mask data/input/cropmasks/irrigated_crops_Afg.tif --name irrigated
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from pyproj import Geod
from rasterio.features import rasterize
from rasterio.transform import Affine
from rasterio.warp import Resampling, reproject

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LABELS = ("SPEI-3_wet_end_12-05_below_-1.5", "SPEI-6_all_months_below_-1.5")
DEFAULT_MASK = ROOT / "data" / "input" / "cropmasks" / "AF_109_Cropland_2022.tif"
DEFAULT_ADM2 = ROOT / "data" / "input" / "admin_boundaries" / "afg_adm2_districts_401.gpkg"
OUT_DIR = ROOT / "data" / "output" / "cropland_by_drought_class"
SUB = 40  # sub-cells per class cell and axis: 0.1 deg / 40 = 0.0025 deg
CLASSES = (1, 2, 3, 4)
WEIGHTS = {1: 0.0, 2: 1.0, 3: 1.5, 4: 2.0}  # drought class weights for the weighted area (team decision 2026-12-11)
ADM2_KEEP = ["adm2_pcode", "adm2_name", "adm1_pcode", "adm1_name"]


def read_class(label: str) -> tuple[np.ndarray, Affine, object, dict]:
    scale = re.match(r"SPEI-(\d+)_", label).group(1)
    path = ROOT / "data" / "interim" / f"SPEI-{scale}_indicators" / label / f"{label}_drought_month_share_class.tif"
    with rasterio.open(path) as src:
        names = dict(item.split(": ", 1) for item in src.tags()["classes"].split("; "))
        print(f"{label}: class scheme '{src.tags().get('scheme', 'myanmar')}'")
        return src.read(1), src.transform, src.crs, {int(k): v for k, v in names.items()}


def row_cell_area_ha(transform: Affine, height: int) -> np.ndarray:
    """Ellipsoidal area (ha) of one grid cell in each row (cells in a row have equal area)."""
    geod = Geod(ellps="WGS84")
    x0, dx, y0, dy = transform.c, transform.a, transform.f, transform.e
    areas = np.empty(height)
    for r in range(height):
        top, bottom = y0 + r * dy, y0 + (r + 1) * dy
        area, _ = geod.polygon_area_perimeter([x0, x0 + dx, x0 + dx, x0], [top, top, bottom, bottom])
        areas[r] = abs(area) / 1e4
    return areas


def mask_fraction(mask_path: Path, transform: Affine, shape: tuple[int, int], crs) -> np.ndarray:
    """Mask (1 = in mask) as a fraction per work-grid cell.

    Nodata is set to 0 before resampling. Some masks store "not in mask" as nodata (the irrigated layer has no 0
    class); left as nodata, average resampling would skip those pixels and give any cell that touches a single
    mask pixel a fraction of 1.
    """
    with rasterio.open(mask_path) as src:
        data = src.read(1)
        src_transform, src_crs, nodata = src.transform, src.crs, src.nodata
    out = ~np.isfinite(data) if np.issubdtype(data.dtype, np.floating) else np.zeros(data.shape, bool)
    if nodata is not None:
        out |= data == nodata
    values = np.unique(data[~out])
    if not set(values.tolist()) <= {0, 1}:
        raise SystemExit(f"{mask_path.name}: expected a 0/1 mask, found values {values[:10]}")
    data = np.where(out, 0, data).astype(np.uint8)
    frac = np.zeros(shape, dtype=np.float32)
    reproject(
        data, frac,
        src_transform=src_transform, src_crs=src_crs, src_nodata=None,
        dst_transform=transform, dst_crs=crs, dst_nodata=None,
        resampling=Resampling.average,
    )
    return frac


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--labels", nargs="+", default=list(DEFAULT_LABELS), help="indicator labels (one per SPEI scale)")
    p.add_argument("--mask", type=Path, default=DEFAULT_MASK, help="0/1 land mask raster")
    p.add_argument("--name", default="cropland", help="mask name used in the output file names")
    p.add_argument("--adm2", type=Path, default=DEFAULT_ADM2)
    args = p.parse_args()

    prefixes = {lab: "s" + re.match(r"SPEI-(\d+)_", lab).group(1) for lab in args.labels}
    if len(set(prefixes.values())) != len(prefixes):
        raise SystemExit("give at most one label per SPEI scale (column prefixes would collide)")

    # Work grid nested in the class grid (all class rasters must share one grid)
    classes = {lab: read_class(lab) for lab in args.labels}
    (cls0, t_cls, crs, _), *rest = classes.values()
    if any(t != t_cls or c.shape != cls0.shape for c, t, _, _ in rest):
        raise SystemExit("class rasters are on different grids")
    shape = (cls0.shape[0] * SUB, cls0.shape[1] * SUB)
    t_work = t_cls * Affine.scale(1 / SUB)

    frac = mask_fraction(args.mask, t_work, shape, crs)
    area = frac * row_cell_area_ha(t_work, shape[0])[:, None]  # mask ha per sub-cell

    adm2 = gpd.read_file(args.adm2).to_crs(crs).reset_index(drop=True)
    if adm2.adm2_pcode.duplicated().any():
        raise SystemExit("ADM2 pcodes are not unique")
    ids = rasterize(((g, i + 1) for i, g in enumerate(adm2.geometry)), out_shape=shape, transform=t_work, dtype="uint16")
    n = len(adm2) + 1  # id 0 = outside all districts

    table = adm2[ADM2_KEEP].copy()
    total_col = f"{args.name}_ha"
    table[total_col] = np.bincount(ids.ravel(), weights=area.ravel(), minlength=n)[1:]

    total_mask = float(area.sum())
    outside = float(area[ids == 0].sum())
    print(f"{args.name}: {total_mask:,.0f} ha on the work grid, {outside:,.0f} ha ({outside / total_mask:.2%}) "
          f"with centre outside every ADM2 district (dropped)")

    for lab, (cls, _, _, class_names) in classes.items():
        pre = prefixes[lab]
        cls_fine = np.repeat(np.repeat(cls, SUB, axis=0), SUB, axis=1)
        if not set(np.unique(cls_fine).tolist()) <= {0, *CLASSES}:
            raise SystemExit(f"{lab}: unexpected class values")
        sums = np.bincount((ids.astype(np.int64) * 5 + cls_fine).ravel(), weights=area.ravel(), minlength=n * 5)
        sums = sums.reshape(n, 5)[1:]  # rows = districts, cols = class 0..4
        classed = sums[:, 1:].sum(axis=1)
        for k in CLASSES:
            table[f"{pre}_c{k}_ha"] = sums[:, k]
        with np.errstate(invalid="ignore", divide="ignore"):
            for k in CLASSES:
                table[f"{pre}_c{k}_pct"] = np.where(classed > 0, sums[:, k] / classed * 100, np.nan)
            table[f"{pre}_c34_pct"] = np.where(classed > 0, sums[:, 3:].sum(axis=1) / classed * 100, np.nan)
        table[f"{pre}_dom_cls"] = np.where(classed > 0, sums[:, 1:].argmax(axis=1) + 1, 0).astype(np.uint8)
        table[f"{pre}_weighted_ha"] = sum(WEIGHTS[k] * sums[:, k] for k in CLASSES)
        with np.errstate(invalid="ignore", divide="ignore"):
            table[f"{pre}_weighted_idx"] = np.where(table[total_col] > 0, table[f"{pre}_weighted_ha"] / table[total_col], np.nan)

        # Checks and national summary
        if not np.allclose(sums.sum(axis=1), table[total_col], rtol=1e-9, atol=1e-6):
            raise SystemExit(f"{lab}: class columns do not add up to the district total")
        nat = sums.sum(axis=0)
        print(f"\n{lab}  ({pre})")
        for k in CLASSES:
            print(f"    class {k} ({class_names[k]:>28}): {nat[k]:12,.0f} ha  {nat[k] / nat[1:].sum() * 100:5.1f} %")
        print(f"    no class        : {nat[0]:12,.0f} ha  ({nat[0] / nat.sum():.2%} of all {args.name})")
        print(f"    weighted        : {table[f'{pre}_weighted_ha'].sum():12,.0f} ha  (weights {WEIGHTS})")
        print(f"    districts by dominant class: "
              f"{dict(sorted(pd.Series(table[f'{pre}_dom_cls']).value_counts().to_dict().items()))}")

    num = table.select_dtypes("number").columns
    table[num] = table[num].round(2)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stem = f"adm2_{args.name}_by_drought_class"
    gpd.GeoDataFrame(table, geometry=adm2.geometry, crs=adm2.crs).to_file(OUT_DIR / f"{stem}.gpkg", layer="adm2", driver="GPKG")
    table.to_csv(OUT_DIR / f"{stem}.csv", index=False)
    print(f"\n-> {(OUT_DIR / stem).relative_to(ROOT)}.gpkg / .csv  ({len(table)} districts, "
          f"{int((table[total_col] == 0).sum())} without {args.name})")


if __name__ == "__main__":
    main()
