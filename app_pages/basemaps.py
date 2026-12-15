"""Online backgrounds for programme territory maps. No evidence is sent as a layer."""
import streamlit as st


def basemap(key):
    choices = ["Satellite", "Terrain", "Streets", "No tiles"]
    widget = "basemap_" + key
    def remember():
        st.session_state["map_background"] = st.session_state[widget]
    choice = st.radio("Map background", choices, horizontal=True, key=widget,
                      index=choices.index(st.session_state.get("map_background", "Satellite")),
                      on_change=remember, label_visibility="collapsed")
    if choice == "Terrain":
        return {"version": 8, "sources": {"topo": {
            "type": "raster", "tileSize": 256, "maxzoom": 18,
            "attribution": 'Esri World Topographic Map · <a href="https://www.arcgis.com/home/item.html?id=30e5fe3149c34df1ba922e6f5bbf808f">Sources</a> · © OpenStreetMap contributors',
            "tiles": ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}"]
        }}, "layers": [{"id": "relief", "type": "raster", "source": "topo"}]}
    return {"Satellite": "satellite-streets", "Streets": "carto-positron", "No tiles": "white-bg"}[choice]
