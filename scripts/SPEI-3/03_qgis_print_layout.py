"""Style the GMID layers in the QGIS project and build an A4 print layout comparing SPEI-3 (wet season) and SPEI-6.

Run with the QGIS LTR Python (the project is saved with QGIS 3.40), with QGIS closed:
    C:\\OSGeo4W\\bin\\python-qgis-ltr.bat scripts\\SPEI-3\\03_qgis_print_layout.py

What it does (in afghanistan_drought_exposure.qgz; a timestamped backup is written next to it first)
    - Both drought-month share rasters: Turbo pseudocolour, shared 0-20 % scale (values above 20 % get the top
      colour), continuous horizontal legend bar.
    - OpenStreetMap: greyscale and 60 % opacity, so the data stands out.
    - ADM1: dark grey outline, no fill, labels off. ADM2: thin grey outline.
    - New layer "Highlighted provinces" (ADM1 subset Daykundi AF24, Samangan AF20): black outline with white casing
      and name labels.
    - Print layout "GMID drought-month share (A4)": two maps (SPEI-3 wet season, SPEI-6 all months, UTM 42N),
      shared legend, scale bar, north arrow, sources. Replaced if it already exists.

Outputs
    afghanistan_drought_exposure.qgz                       styled layers + layout
    qgis_layouts/GMID_drought_month_share_A4.qpt           layout template (works with this project's layer ids)
    results/figures/GMID/GMID_drought_month_share_A4.pdf / .png   exports of the layout
"""

from __future__ import annotations

import shutil
import sys
from datetime import datetime
from pathlib import Path

from qgis.core import (
    QgsApplication, QgsColorRampLegendNodeSettings, QgsColorRampShader, QgsCoordinateReferenceSystem,
    QgsCoordinateTransform, QgsFillSymbol, QgsGradientColorRamp, QgsGradientStop, QgsLayerTree, QgsLayout,
    QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemLegend, QgsLayoutItemMap, QgsLayoutItemPage, QgsLayoutItemPicture,
    QgsLayoutItemScaleBar, QgsLayoutMeasurement, QgsLayoutPoint, QgsMapLayerLegendUtils, QgsLayoutSize, QgsLegendStyle, QgsPalLayerSettings,
    QgsPrintLayout, QgsProject, QgsRasterShader, QgsReadWriteContext, QgsRectangle, QgsSimpleLineSymbolLayer,
    QgsSingleBandPseudoColorRenderer, QgsStyle, QgsTextBufferSettings, QgsTextFormat, QgsUnitTypes, QgsVectorLayer,
    QgsVectorLayerSimpleLabeling, Qgis,
)
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "afghanistan_drought_exposure.qgz"
QPT = ROOT / "qgis_layouts" / "GMID_drought_month_share_A4.qpt"
EXPORT = ROOT / "results" / "figures" / "GMID" / "GMID_drought_month_share_A4"
LAYOUT_NAME = "GMID drought-month share (A4)"
HIGHLIGHT = {"AF24": "Daykundi", "AF20": "Samangan"}
HIGHLIGHT_LAYER = "Highlighted provinces"
VMIN, VMAX = 0.0, 20.0
TURBO = ["#30123b", "#4559cb", "#3e9bfe", "#19d5cd", "#46f884", "#a4fc3c", "#e1dd37", "#fea431", "#f05b12",
         "#c32503", "#7a0403"]  # matplotlib turbo, fallback if the QGIS style has no "Turbo" ramp
FONT = "Arial"
GREY = QColor("#333333")


def find_layer(project: QgsProject, source_part: str):
    hits = [l for l in project.mapLayers().values()
            if source_part in l.source().replace("\\", "/") and l.name() != HIGHLIGHT_LAYER]
    if len(hits) != 1:
        sys.exit(f"ERROR: expected one layer with source containing {source_part!r}, found {len(hits)}")
    return hits[0]


def turbo_ramp() -> QgsGradientColorRamp:
    ramp = QgsStyle.defaultStyle().colorRamp("Turbo")
    if ramp is not None:
        return ramp
    stops = [QgsGradientStop(i / 10, QColor(c)) for i, c in enumerate(TURBO[1:-1], start=1)]
    return QgsGradientColorRamp(QColor(TURBO[0]), QColor(TURBO[-1]), False, stops)


def style_raster(layer, ramp) -> None:
    fcn = QgsColorRampShader(VMIN, VMAX, ramp.clone(), QgsColorRampShader.Interpolated, QgsColorRampShader.Continuous)
    items = [QgsColorRampShader.ColorRampItem(VMIN + (VMAX - VMIN) * i / 20, ramp.color(i / 20), "")
             for i in range(21)]
    fcn.setColorRampItemList(items)
    fcn.setClip(False)  # values above 20 % keep the top colour
    legend = QgsColorRampLegendNodeSettings()
    legend.setUseContinuousLegend(True)
    legend.setOrientation(Qt.Horizontal)
    legend.setMinimumLabel(f"{VMIN:g} %")
    legend.setMaximumLabel(f"≥ {VMAX:g} %")
    fcn.setLegendSettings(legend)
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(fcn)
    renderer = QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader)
    renderer.setClassificationMin(VMIN)
    renderer.setClassificationMax(VMAX)
    layer.setRenderer(renderer)
    layer.triggerRepaint()


def outline_symbol(*lines: tuple[str, float]) -> QgsFillSymbol:
    """Fill symbol without fill; one outline per (colour, width mm), drawn bottom to top."""
    sym = QgsFillSymbol()
    sym.deleteSymbolLayer(0)
    for color, width in lines:
        sl = QgsSimpleLineSymbolLayer(QColor(color), width)
        sl.setPenJoinStyle(Qt.RoundJoin)
        sym.appendSymbolLayer(sl)
    return sym


def text_format(size: float, bold: bool = False, color: QColor = GREY) -> QgsTextFormat:
    fmt = QgsTextFormat()
    font = QFont(FONT)
    font.setBold(bold)
    fmt.setFont(font)
    fmt.setSize(size)
    fmt.setSizeUnit(Qgis.RenderUnit.Points)
    fmt.setColor(color)
    return fmt


def add_label(layout, text: str, x: float, y: float, w: float, h: float, size: float, bold=False, color=GREY):
    item = QgsLayoutItemLabel(layout)
    item.setText(text)
    item.setTextFormat(text_format(size, bold, color))
    item.setMode(QgsLayoutItemLabel.ModeFont)
    item.attemptMove(QgsLayoutPoint(x, y, QgsUnitTypes.LayoutMillimeters))
    item.attemptResize(QgsLayoutSize(w, h, QgsUnitTypes.LayoutMillimeters))
    layout.addLayoutItem(item)
    return item


def main() -> None:
    app = QgsApplication([], True)  # GUI support for fonts in the layout export
    app.initQgis()
    try:
        backup = PROJECT.with_name(f"{PROJECT.stem}_backup_{datetime.now():%Y%m%d_%H%M%S}.qgz")
        shutil.copy2(PROJECT, backup)
        project = QgsProject.instance()
        if not project.read(str(PROJECT)):
            sys.exit(f"ERROR: could not read {PROJECT}")

        spei3 = find_layer(project, "SPEI-3_wet_end_12-05_below_-1.5_drought_month_share_percent.tif")
        spei6 = find_layer(project, "SPEI-6_all_months_below_-1.5_drought_month_share_percent.tif")
        adm1 = find_layer(project, "afg_admin1.shp")
        adm2 = find_layer(project, "afg_admin2.shp")
        osm = find_layer(project, "tile.openstreetmap.org")

        # --- layer styling
        ramp = turbo_ramp()
        for layer in (spei3, spei6):
            style_raster(layer, ramp)
        osm.hueSaturationFilter().setGrayscaleMode(1)  # by lightness
        osm.setOpacity(0.6)
        adm1.renderer().setSymbol(outline_symbol(("#333333", 0.3)))
        adm1.setLabelsEnabled(False)
        adm2.renderer().setSymbol(outline_symbol(("#666666", 0.15)))
        adm2.setOpacity(0.6)
        for layer in (adm1, adm2, osm):
            layer.triggerRepaint()

        # highlight layer (replaced if it exists)
        hl_name = HIGHLIGHT_LAYER
        for old in project.mapLayersByName(hl_name):
            project.removeMapLayer(old.id())
        hl = QgsVectorLayer(adm1.source(), hl_name, "ogr")
        hl.setSubsetString(f"\"adm1_pcode\" IN ({', '.join(repr(p) for p in HIGHLIGHT)})")
        hl.renderer().setSymbol(outline_symbol(("#ffffff", 1.6), ("#000000", 0.7)))
        pal = QgsPalLayerSettings()
        pal.fieldName = "adm1_name"
        pal.placement = Qgis.LabelPlacement.OverPoint
        fmt = text_format(9, bold=True, color=QColor("#000000"))
        buf = QgsTextBufferSettings()
        buf.setEnabled(True)
        buf.setSize(1.0)
        buf.setColor(QColor("#ffffff"))
        fmt.setBuffer(buf)
        pal.setFormat(fmt)
        hl.setLabeling(QgsVectorLayerSimpleLabeling(pal))
        hl.setLabelsEnabled(True)
        project.addMapLayer(hl, False)
        project.layerTreeRoot().insertLayer(0, hl)

        # --- layout
        manager = project.layoutManager()
        if (old := manager.layoutByName(LAYOUT_NAME)) is not None:
            manager.removeLayout(old)
        layout = QgsPrintLayout(project)
        layout.initializeDefaults()  # one A4 page
        layout.setName(LAYOUT_NAME)
        layout.pageCollection().page(0).setPageSize("A4", QgsLayoutItemPage.Landscape)

        add_label(layout, "How often is Afghanistan in severe drought?", 10, 7, 277, 9, 18, bold=True)
        add_label(layout, "Share of months with SPEI ≤ −1.5 (severe drought), GMID best-fit SPEI, 1995–2024. "
                          "In a normal climate the share would be about 6.7 %.", 10, 16, 277, 6, 10)

        utm = QgsCoordinateReferenceSystem("EPSG:32642")
        to_utm = QgsCoordinateTransform(adm1.crs(), utm, project)
        afg = to_utm.transformBoundingBox(adm1.extent())
        map_w, map_h, top = 136.0, 112.0, 36.0
        panels = (
            (10.0, spei3, "A  SPEI-3, wet season",
             "3-month windows Oct–Dec to Mar–May (end months Dec–May), 1996–2024"),
            (151.0, spei6, "B  SPEI-6, all months", "6-month windows ending in every month, 1995–2024"),
        )
        maps = []
        for x, raster, head, sub in panels:
            add_label(layout, head, x, top - 11, map_w, 6, 12, bold=True)
            add_label(layout, sub, x, top - 5.5, map_w, 5, 8.5, color=QColor("#555555"))
            m = QgsLayoutItemMap(layout)
            m.attemptMove(QgsLayoutPoint(x, top, QgsUnitTypes.LayoutMillimeters))
            m.attemptResize(QgsLayoutSize(map_w, map_h, QgsUnitTypes.LayoutMillimeters))
            m.setCrs(utm)
            m.setLayers([hl, adm1, adm2, raster, osm])
            m.setKeepLayerSet(True)
            m.setKeepLayerStyles(False)
            ext = QgsRectangle(afg)
            ext.scale(1.06)
            # match the item's aspect ratio
            if ext.width() / ext.height() < map_w / map_h:
                ext.setXMinimum(ext.center().x() - ext.height() * map_w / map_h / 2)
                ext.setXMaximum(ext.center().x() + ext.height() * map_w / map_h / 2)
            else:
                cy, half = ext.center().y(), ext.width() * map_h / map_w / 2
                ext.setYMinimum(cy - half)
                ext.setYMaximum(cy + half)
            m.setExtent(ext)
            m.setFrameEnabled(True)
            m.setFrameStrokeColor(QColor("#999999"))
            m.setFrameStrokeWidth(QgsLayoutMeasurement(0.2, QgsUnitTypes.LayoutMillimeters))
            layout.addLayoutItem(m)
            maps.append(m)

        # legends: the shared colour bar (wide symbol) and the boundaries (normal patches), side by side
        keep_alive = []

        def make_legend(entries, x, symbol_w, symbol_h, columns=1):
            legend = QgsLayoutItemLegend(layout)
            legend.setLinkedMap(maps[0])
            legend.setAutoUpdateModel(False)
            root = QgsLayerTree()
            for layer, name in entries:
                node = root.addLayer(layer)
                node.setCustomProperty("legend/title-label", name)
                if layer.type() == Qgis.LayerType.Raster:
                    QgsMapLayerLegendUtils.setLegendNodeOrder(node, [1])  # drop the "Band 1 (Gray)" line
            legend.model().setRootGroup(root)
            legend.setTitle("")
            legend.setColumnCount(columns)
            legend.setSymbolWidth(symbol_w)
            legend.setSymbolHeight(symbol_h)
            for style in (QgsLegendStyle.Group, QgsLegendStyle.Subgroup):
                legend.rstyle(style).setTextFormat(text_format(9, bold=True))
            legend.rstyle(QgsLegendStyle.SymbolLabel).setTextFormat(text_format(8.5))
            legend.attemptMove(QgsLayoutPoint(x, top + map_h + 4, QgsUnitTypes.LayoutMillimeters))
            legend.setResizeToContents(True)
            legend.setBackgroundEnabled(False)
            layout.addLayoutItem(legend)
            for node in root.findLayers():
                legend.model().refreshLayerLegend(node)
            legend.adjustBoxSize()
            keep_alive.append(root)  # the legend model does not own its root; keep it until the export is done
            return legend

        make_legend([(spei3, "Drought-month share (% of counted months)")], 10, 70, 4)
        make_legend([(hl, "Highlighted provinces (Daykundi, Samangan)"), (adm1, "Province boundary"),
                     (adm2, "District boundary")], 95, 8, 4.5)

        bar = QgsLayoutItemScaleBar(layout)
        bar.setLinkedMap(maps[1])
        bar.setStyle("Single Box")
        bar.setUnits(QgsUnitTypes.DistanceKilometers)
        bar.setUnitLabel("km")
        bar.setNumberOfSegments(2)
        bar.setNumberOfSegmentsLeft(0)
        bar.setUnitsPerSegment(100)
        bar.setTextFormat(text_format(8))
        bar.setHeight(2)
        bar.attemptMove(QgsLayoutPoint(215, top + map_h + 6, QgsUnitTypes.LayoutMillimeters))
        layout.addLayoutItem(bar)
        bar.update()

        arrow = QgsLayoutItemPicture(layout)
        arrow.setPicturePath(str(Path(QgsApplication.svgPaths()[0]) / "arrows" / "NorthArrow_02.svg"))
        arrow.attemptMove(QgsLayoutPoint(277, top + map_h + 3, QgsUnitTypes.LayoutMillimeters))
        arrow.attemptResize(QgsLayoutSize(9, 13, QgsUnitTypes.LayoutMillimeters))
        arrow.setLinkedMap(maps[1])
        layout.addLayoutItem(arrow)

        add_label(layout,
                  "Drought month: SPEI ≤ −1.5. SPEI-3 counts only windows inside the Oct–May wet season (FEWS NET); "
                  "the Jul–Aug monsoon rain in the east is not counted. No minimum run length. Colour scale capped "
                  "at 20 %.\nData: GMID best-fit SPEI-3 and SPEI-6, 0.1° (Noguera et al. 2026). Boundaries: OCHA "
                  "COD-AB. Basemap: © OpenStreetMap contributors. Projection: WGS 84 / UTM 42N. HeiGIT, "
                  f"{datetime.now():%B %Y}.",
                  10, 186, 277, 14, 7.5, color=QColor("#555555"))

        manager.addLayout(layout)

        # --- save and export
        QPT.parent.mkdir(parents=True, exist_ok=True)
        layout.saveAsTemplate(str(QPT), QgsReadWriteContext())
        EXPORT.parent.mkdir(parents=True, exist_ok=True)
        exporter = QgsLayoutExporter(layout)
        pdf = QgsLayoutExporter.PdfExportSettings()
        pdf.dpi = 300
        img = QgsLayoutExporter.ImageExportSettings()
        img.dpi = 200
        r1 = exporter.exportToPdf(str(EXPORT.with_suffix(".pdf")), pdf)
        r2 = exporter.exportToImage(str(EXPORT.with_suffix(".png")), img)
        if not project.write(str(PROJECT)):
            sys.exit(f"ERROR: could not write {PROJECT} (backup: {backup})")
        print(f"Backup:   {backup}")
        print(f"Project:  {PROJECT} (layout '{LAYOUT_NAME}')")
        print(f"Template: {QPT}")
        print(f"Exports:  {EXPORT}.pdf / .png (status {r1}, {r2}; 0 = success)")
    finally:
        app.exitQgis()


if __name__ == "__main__":
    main()
