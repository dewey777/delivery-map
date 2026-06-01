"""Folium map builder with KML and CSV export for Dating Map MVP."""

import csv
import io
import xml.etree.ElementTree as ET

import folium

from src.models import AnalyzedPlace, OptimizedRoute


def build_map(
    places: list[AnalyzedPlace], route: OptimizedRoute | None = None
) -> folium.Map:
    """Build a Folium map with colored markers and optional route polyline."""
    if not places:
        return folium.Map(location=[35.6762, 139.6503], zoom_start=5)

    lats = [p.lat for p in places]
    lngs = [p.lng for p in places]
    center_lat = sum(lats) / len(lats)
    center_lng = sum(lngs) / len(lngs)

    m = folium.Map(location=[center_lat, center_lng])

    for place in places:
        score = place.analysis.overall_score
        if score >= 80:
            color = "green"
        elif score >= 60:
            color = "orange"
        else:
            color = "red"

        icon_name = "warning-sign" if place.analysis.is_tourist_trap else "cutlery"
        icon = folium.Icon(color=color, icon=icon_name, prefix="fa")

        dishes_html = ""
        if place.analysis.recommended_dishes:
            dishes_html = (
                "🍽️ 추천: " + ", ".join(place.analysis.recommended_dishes) + "<br>"
            )

        popup_html = (
            f"<b>{place.name}</b> ({score}점)<br>"
            f"⭐ {place.rating} ({place.user_rating_count}개 리뷰)<br>"
            f"<p>{place.analysis.summary}</p>"
            f"{dishes_html}"
            f'<a href="{place.google_maps_uri}" target="_blank">📍 Google Maps에서 보기</a>'
        )

        folium.Marker(
            location=[place.lat, place.lng],
            popup=folium.Popup(popup_html, max_width=300),
            icon=icon,
        ).add_to(m)

    bounds = [[min(lats), min(lngs)], [max(lats), max(lngs)]]
    m.fit_bounds(bounds)

    if route and len(route.places) >= 2:
        route_coords = [(p.lat, p.lng) for p in route.places]
        folium.PolyLine(
            locations=route_coords, color="blue", weight=3, opacity=0.7
        ).add_to(m)

        for idx, place in enumerate(route.places, start=1):
            folium.Marker(
                location=[place.lat, place.lng],
                icon=folium.DivIcon(
                    html=f'<div style="font-size:12px;font-weight:bold;'
                    f"background:white;border:2px solid blue;border-radius:50%;"
                    f'width:24px;height:24px;text-align:center;line-height:24px;">'
                    f"{idx}</div>",
                    icon_size=(24, 24),
                    icon_anchor=(12, 12),
                ),
            ).add_to(m)

    return m


def export_kml(places: list[AnalyzedPlace], name: str = "맛집 리스트") -> str:
    """Generate valid KML 2.2 XML string from analyzed places."""
    kml = ET.Element("kml", xmlns="http://www.opengis.net/kml/2.2")
    document = ET.SubElement(kml, "Document")
    name_el = ET.SubElement(document, "name")
    name_el.text = name

    for place in places:
        placemark = ET.SubElement(document, "Placemark")
        pm_name = ET.SubElement(placemark, "name")
        pm_name.text = place.name
        pm_desc = ET.SubElement(placemark, "description")
        pm_desc.text = f"{place.analysis.overall_score}점 - {place.analysis.summary}"
        point = ET.SubElement(placemark, "Point")
        coords = ET.SubElement(point, "coordinates")
        coords.text = f"{place.lng},{place.lat},0"

    tree = ET.ElementTree(kml)
    buffer = io.StringIO()
    tree.write(buffer, encoding="unicode", xml_declaration=True)
    return buffer.getvalue()


def export_csv(places: list[AnalyzedPlace]) -> str:
    """Export places to UTF-8 BOM CSV string for Excel compatibility."""
    output = io.StringIO()
    output.write("\ufeff")

    writer = csv.writer(output, quoting=csv.QUOTE_ALL)
    writer.writerow(
        ["name", "address", "rating", "score", "summary", "lat", "lng", "google_maps_url"]
    )

    for place in places:
        writer.writerow([
            place.name,
            place.address,
            place.rating,
            place.analysis.overall_score,
            place.analysis.summary,
            place.lat,
            place.lng,
            place.google_maps_uri,
        ])

    return output.getvalue()
