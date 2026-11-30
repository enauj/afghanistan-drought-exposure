from pathlib import Path

import geopandas as gpd
import rasterio
from rasterio.mask import mask


# -----------------------------
# User settings
# -----------------------------

BASE_DIR = Path(".")  # folder where SPEI-6_global and admin_boundaries are located

SPEI_DIR = BASE_DIR / "SPEI-6_global"
ADMIN0_PATH = BASE_DIR / "admin_boundaries" / "mmr_admin0.shp"
OUT_DIR = BASE_DIR / "SPEI-6_myanmar_clipped"

OUT_DIR.mkdir(parents=True, exist_ok=True)


# -----------------------------
# Helper function
# -----------------------------

def find_spei_rasters(folder: Path):
    """
    Recursively finds SPEI rasters inside SPEI_DIR, including files nested
    in year folders.

    Accepts files that:
    - start with 'spe06'
    - end with .tif or .tiff
    - or have no extension
    """
    if not folder.exists():
        raise FileNotFoundError(f"SPEI folder does not exist: {folder.resolve()}")

    candidates = []

    for path in folder.rglob("*"):
        if path.is_file():
            name = path.name.lower()

            if (
                name.startswith("spe06")
                and (
                    name.endswith(".tif")
                    or name.endswith(".tiff")
                    or path.suffix == ""
                )
            ):
                candidates.append(path)

    return sorted(candidates)


# -----------------------------
# Load Myanmar boundary
# -----------------------------

if not ADMIN0_PATH.exists():
    raise FileNotFoundError(f"Admin boundary not found: {ADMIN0_PATH}")

admin0 = gpd.read_file(ADMIN0_PATH)

if admin0.empty:
    raise ValueError("The admin0 shapefile is empty.")

# Dissolve all features into one Myanmar boundary
admin0 = admin0.dissolve()


# -----------------------------
# Find SPEI rasters
# -----------------------------

spei_files = find_spei_rasters(SPEI_DIR)

if not spei_files:
    print("Current working directory:", Path.cwd())
    print("Looking for SPEI folder at:", SPEI_DIR.resolve())
    print("Does SPEI folder exist?", SPEI_DIR.exists())

    if SPEI_DIR.exists():
        print("First 30 files/folders found recursively:")
        for p in list(SPEI_DIR.rglob("*"))[:30]:
            print(" -", p)

    raise FileNotFoundError(f"No SPEI rasters found in: {SPEI_DIR}")

print(f"Found {len(spei_files)} SPEI rasters.")


# -----------------------------
# Clip rasters
# -----------------------------

for i, raster_path in enumerate(spei_files, start=1):
    print(f"[{i}/{len(spei_files)}] Clipping {raster_path}")

    with rasterio.open(raster_path) as src:
        # Reproject Myanmar boundary to raster CRS
        admin0_reprojected = admin0.to_crs(src.crs)

        geometries = [
            geom for geom in admin0_reprojected.geometry
            if geom is not None and not geom.is_empty
        ]

        if not geometries:
            raise ValueError("No valid geometries found after reprojection.")

        clipped_array, clipped_transform = mask(
            src,
            geometries,
            crop=True,
            nodata=src.nodata
        )

        out_meta = src.meta.copy()
        out_meta.update({
            "height": clipped_array.shape[1],
            "width": clipped_array.shape[2],
            "transform": clipped_transform,
            "driver": "GTiff",
            "compress": "lzw"
        })

        # Preserve nested year folder structure in output
        relative_path = raster_path.relative_to(SPEI_DIR)
        relative_folder = relative_path.parent

        out_folder = OUT_DIR / relative_folder
        out_folder.mkdir(parents=True, exist_ok=True)

        # Ensure output has .tif extension
        out_name = raster_path.stem + "_MMR_clipped.tif"
        out_path = out_folder / out_name

        with rasterio.open(out_path, "w", **out_meta) as dst:
            dst.write(clipped_array)

print(f"Done. Clipped rasters saved to: {OUT_DIR}")